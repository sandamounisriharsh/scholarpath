from __future__ import annotations

import json
import math
from pathlib import Path
import re
from typing import List
import uuid

from app.db.database import Database, utc_now_iso
from app.db.models import (
    ResumeAnalysisResponse,
    ResumeHistoryItem,
    ResumeLLMReport,
)
from app.services.document_parser import (
    SUPPORTED_RESUME_EXTENSIONS,
    extract_full_text,
)
from app.services.gemini_client import GeminiClientWrapper
from app.services.skill_profile import SkillProfileService


RESUME_SYSTEM_INSTRUCTION = """You are SkillBridge AI's Resume & Job-Fit Analyzer.
Analyze the student's resume against the target job description objectively and constructively.

STRICT GROUNDING & ANTI-HALLUCINATION RULES:
1. For bullet_rewrites, preserve ONLY the student's actual experience, tools, scope, and facts from the resume.
2. NEVER invent achievements, percentages, metrics, revenue figures, user counts, or technologies that do not appear in the resume.
3. For matched_skills, cite concrete evidence present in the resume.
4. For missing_skills, list competencies required or strongly preferred in the job description that are absent or unclear in the resume, ranked by importance (high, medium, low).
5. Consider both the semantic similarity score and the deterministic ATS structural audit warnings when scoring ats_readiness and job_fit_score.

READABILITY RULES:
- Write `summary` in 2-3 crisp, plain-English sentences: biggest strength, main gap, and top priority action.
- Keep `evidence_or_note` and `reason` concise (1 short sentence each) so the report is easy to scan quickly."""


def run_ats_checks(resume_text: str, page_or_section_count: int, file_type: str) -> List[str]:
    """Run deterministic ATS readability and structural checks on extracted resume text."""
    warnings: List[str] = []
    stripped = resume_text.strip()
    char_count = len(stripped)

    if char_count < 250:
        warnings.append(
            f"Very low extractable text ({char_count} chars). If this is a scanned or image-based PDF, ATS parsers may fail to read it."
        )

    lowered = stripped.lower()

    has_email = bool(re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", stripped))
    has_phone = bool(re.search(r"(?:\+?\d[\d\s\-()]{7,}\d)", stripped))
    if not has_email:
        warnings.append("No email address detected in extracted resume text; ensure contact info is in selectable text (not inside a header image).")
    if not has_phone:
        warnings.append("No phone number detected in extracted resume text.")

    section_checks = {
        "Experience / Projects": ("experience", "employment", "work history", "projects", "internship"),
        "Education": ("education", "academic", "university", "bachelor", "master", "degree", "b.tech", "b.s."),
        "Skills": ("skills", "technologies", "technical stack", "competencies", "tools"),
    }
    for label, keywords in section_checks.items():
        if not any(kw in lowered for kw in keywords):
            warnings.append(f"Standard ATS section '{label}' was not clearly detected.")

    lines = [line.strip() for line in stripped.splitlines() if line.strip()]
    if lines:
        pipe_lines = sum(1 for line in lines if line.count("|") >= 2 or "\t" in line)
        if pipe_lines / len(lines) > 0.25:
            warnings.append(
                "Detected heavy table or multi-column separators ('|' or tabs), which can scramble reading order in legacy ATS parsers."
            )
        short_fragment_lines = sum(1 for line in lines if len(line) <= 2)
        if len(lines) >= 15 and short_fragment_lines / len(lines) > 0.2:
            warnings.append(
                "Detected many fragmented 1-2 character lines, which often indicates complex multi-column layout extraction artifacts."
            )

    if file_type == "pdf" and page_or_section_count > 2:
        warnings.append(
            f"Resume spans {page_or_section_count} pages; consider condensing to 1-2 pages for student/early-career ATS screening."
        )
    elif char_count > 10000:
        warnings.append("Resume text exceeds 10,000 characters; consider tightening bullet points for readability.")

    return warnings


def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a <= 0.0 or norm_b <= 0.0:
        return 0.0
    sim = dot / (norm_a * norm_b)
    return round(max(0.0, min(1.0, sim)), 4)


class ResumeAnalyzerAgent:
    """Agent 2: Resume vs JD semantic matching, ATS audit, grounded bullet rewrites, and profile sync."""

    def __init__(
        self,
        db: Database,
        gemini: GeminiClientWrapper,
        skill_profile: SkillProfileService,
    ) -> None:
        self.db = db
        self.gemini = gemini
        self.skill_profile = skill_profile

    def analyze_resume(
        self,
        resume_filename: str,
        resume_bytes: bytes,
        job_title: str,
        jd_text: str,
        student_id: str = "default-student",
    ) -> ResumeAnalysisResponse:
        ext = Path(resume_filename).suffix.lower()
        if ext not in SUPPORTED_RESUME_EXTENSIONS:
            raise ValueError(
                f"Unsupported resume file type '{ext}'. Allowed: {', '.join(sorted(SUPPORTED_RESUME_EXTENSIONS))}"
            )
        if not jd_text.strip():
            raise ValueError("Job description text cannot be empty.")

        self.skill_profile.ensure_student(student_id)
        file_type, resume_text, page_or_section_count = extract_full_text(resume_filename, resume_bytes)
        if not resume_text.strip():
            raise ValueError(
                f"Could not extract any text from '{resume_filename}'. If it is an image-only PDF, export a text-based PDF or DOCX."
            )

        deterministic_warnings = run_ats_checks(resume_text, page_or_section_count, file_type)

        # Compute objective semantic similarity signal via gemini-embedding-2.
        resume_vec = self.gemini.embed_text(resume_text[:6000], task_type="similarity")
        jd_vec = self.gemini.embed_text(jd_text[:6000], task_type="similarity")
        semantic_similarity = _cosine_similarity(resume_vec, jd_vec)

        prompt = (
            f"TARGET JOB TITLE: {job_title.strip() or 'Target Role'}\n"
            f"OBJECTIVE EMBEDDING SIMILARITY (0.0-1.0): {semantic_similarity:.4f}\n"
            f"DETERMINISTIC ATS AUDIT FINDINGS:\n"
            + ("\n".join(f"- {w}" for w in deterministic_warnings) if deterministic_warnings else "- No major structural ATS issues detected.")
            + f"\n\nJOB DESCRIPTION:\n{jd_text.strip()}\n\n"
            f"CANDIDATE RESUME ({Path(resume_filename).name}):\n{resume_text}\n\n"
            "Return a complete, honest structured evaluation. Remember: NEVER invent metrics, tools, or achievements in bullet_rewrites."
        )

        llm_report = self.gemini.generate_structured(
            prompt=prompt,
            response_model=ResumeLLMReport,
            system_instruction=RESUME_SYSTEM_INSTRUCTION,
            temperature=0.1,
        )

        # Merge deterministic ATS warnings + LLM ATS warnings without duplicates.
        combined_warnings: List[str] = []
        seen_warn = set()
        for w in deterministic_warnings + llm_report.ats_warnings:
            cleaned = w.strip()
            if cleaned and cleaned.lower() not in seen_warn:
                seen_warn.add(cleaned.lower())
                combined_warnings.append(cleaned)

        analysis_id = str(uuid.uuid4())
        created_at = utc_now_iso()

        response = ResumeAnalysisResponse(
            id=analysis_id,
            student_id=student_id,
            resume_filename=Path(resume_filename).name,
            job_title=job_title.strip() or "Target Role",
            semantic_similarity=semantic_similarity,
            job_fit_score=llm_report.job_fit_score,
            score_breakdown=llm_report.score_breakdown,
            matched_skills=llm_report.matched_skills,
            missing_skills=llm_report.missing_skills,
            keyword_recommendations=llm_report.keyword_recommendations,
            ats_warnings=combined_warnings,
            bullet_rewrites=llm_report.bullet_rewrites,
            summary=llm_report.summary,
            created_at=created_at,
        )

        with self.db.session() as conn:
            conn.execute(
                """
                INSERT INTO resume_analyses (
                    id, student_id, resume_filename, job_title, jd_text, fit_score, report_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    analysis_id,
                    student_id,
                    response.resume_filename,
                    response.job_title,
                    jd_text.strip(),
                    float(response.job_fit_score),
                    response.model_dump_json(),
                    created_at,
                ),
            )

        self.skill_profile.sync_analysis_to_profile(
            student_id=student_id,
            analysis_id=analysis_id,
            job_title=response.job_title,
            matched_skills=response.matched_skills,
            missing_skills=response.missing_skills,
        )

        return response

    def list_history(self, student_id: str = "default-student") -> List[ResumeHistoryItem]:
        with self.db.session() as conn:
            rows = conn.execute(
                """
                SELECT id, resume_filename, job_title, fit_score, created_at
                FROM resume_analyses
                WHERE student_id = ?
                ORDER BY created_at DESC
                """,
                (student_id,),
            ).fetchall()
        return [ResumeHistoryItem(**dict(r)) for r in rows]

    def get_analysis(self, analysis_id: str) -> ResumeAnalysisResponse | None:
        with self.db.session() as conn:
            row = conn.execute(
                "SELECT report_json FROM resume_analyses WHERE id = ?",
                (analysis_id,),
            ).fetchone()
        if row is None:
            return None
        return ResumeAnalysisResponse.model_validate(json.loads(row["report_json"]))
