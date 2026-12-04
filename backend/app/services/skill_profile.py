from __future__ import annotations

import json
import re
import uuid
from typing import Dict, List, Optional

from app.db.database import Database, utc_now_iso
from app.db.models import (
    AcademicDocumentOut,
    SkillGapOut,
    SkillItem,
    SkillProfileOut,
    StudyRecommendation,
)


def _dedupe_preserve_order(items: List[str]) -> List[str]:
    seen = set()
    result: List[str] = []
    for item in items:
        cleaned = item.strip()
        if not cleaned:
            continue
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            result.append(cleaned)
    return result


class SkillProfileService:
    """Manages the Shared Student Skill Profile and cross-agent feedback loop."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def ensure_student(self, student_id: str, default_name: str = "Alex Student") -> None:
        with self.db.session() as conn:
            row = conn.execute(
                "SELECT id FROM students WHERE id = ?",
                (student_id,),
            ).fetchone()
            if row is None:
                conn.execute(
                    """
                    INSERT INTO students (id, name, target_roles_json, skills_json, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (student_id, default_name, json.dumps([]), json.dumps([]), utc_now_iso()),
                )

    def update_profile(
        self,
        student_id: str,
        name: Optional[str] = None,
        target_roles: Optional[List[str]] = None,
        known_skills: Optional[List[str]] = None,
    ) -> SkillProfileOut:
        self.ensure_student(student_id)
        with self.db.session() as conn:
            row = conn.execute(
                "SELECT name, target_roles_json, skills_json FROM students WHERE id = ?",
                (student_id,),
            ).fetchone()
            new_name = name.strip() if name and name.strip() else row["name"]
            new_roles = (
                _dedupe_preserve_order(target_roles)
                if target_roles is not None
                else json.loads(row["target_roles_json"])
            )
            new_skills = (
                _dedupe_preserve_order(known_skills)
                if known_skills is not None
                else json.loads(row["skills_json"])
            )
            conn.execute(
                """
                UPDATE students
                SET name = ?, target_roles_json = ?, skills_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_name, json.dumps(new_roles), json.dumps(new_skills), utc_now_iso(), student_id),
            )
        return self.get_profile(student_id)

    def sync_analysis_to_profile(
        self,
        student_id: str,
        analysis_id: str,
        job_title: str,
        matched_skills: List[SkillItem],
        missing_skills: List[SkillItem],
    ) -> None:
        """Persist matched and missing skills from Resume Analyzer into the shared profile."""
        self.ensure_student(student_id)
        now = utc_now_iso()
        matched_names = [s.skill.strip() for s in matched_skills if s.skill.strip()]
        matched_lower = {s.lower() for s in matched_names}

        with self.db.session() as conn:
            row = conn.execute(
                "SELECT target_roles_json, skills_json FROM students WHERE id = ?",
                (student_id,),
            ).fetchone()
            existing_roles: List[str] = json.loads(row["target_roles_json"])
            existing_skills: List[str] = json.loads(row["skills_json"])

            updated_roles = _dedupe_preserve_order(existing_roles + ([job_title] if job_title.strip() else []))
            updated_skills = _dedupe_preserve_order(existing_skills + matched_names)

            conn.execute(
                """
                UPDATE students
                SET target_roles_json = ?, skills_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (json.dumps(updated_roles), json.dumps(updated_skills), now, student_id),
            )

            existing_gaps_rows = conn.execute(
                "SELECT id, skill_name, status FROM skill_gaps WHERE student_id = ?",
                (student_id,),
            ).fetchall()
            gap_by_lower: Dict[str, dict] = {
                r["skill_name"].strip().lower(): dict(r) for r in existing_gaps_rows
            }

            # Mark previously open gaps as resolved if matched in this analysis.
            for lower_name, gap_row in gap_by_lower.items():
                if lower_name in matched_lower and gap_row["status"] != "resolved":
                    conn.execute(
                        "UPDATE skill_gaps SET status = 'resolved' WHERE id = ?",
                        (gap_row["id"],),
                    )

            # Upsert missing skills as open gaps.
            for item in missing_skills:
                skill_name = item.skill.strip()
                if not skill_name:
                    continue
                key = skill_name.lower()
                if key in gap_by_lower:
                    existing_gap = gap_by_lower[key]
                    next_status = "open" if existing_gap["status"] == "resolved" else existing_gap["status"]
                    conn.execute(
                        """
                        UPDATE skill_gaps
                        SET priority = ?, source_analysis_id = ?, status = ?
                        WHERE id = ?
                        """,
                        (item.importance, analysis_id, next_status, existing_gap["id"]),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO skill_gaps (
                            id, student_id, skill_name, priority, source_analysis_id, status, created_at
                        )
                        VALUES (?, ?, ?, ?, ?, 'open', ?)
                        """,
                        (str(uuid.uuid4()), student_id, skill_name, item.importance, analysis_id, now),
                    )

    def update_gap_status(self, gap_id: str, status: str) -> Optional[SkillGapOut]:
        with self.db.session() as conn:
            row = conn.execute(
                "SELECT * FROM skill_gaps WHERE id = ?",
                (gap_id,),
            ).fetchone()
            if row is None:
                return None
            conn.execute(
                "UPDATE skill_gaps SET status = ? WHERE id = ?",
                (status, gap_id),
            )
            conn.execute(
                "UPDATE students SET updated_at = ? WHERE id = ?",
                (utc_now_iso(), row["student_id"]),
            )
            updated = conn.execute(
                "SELECT * FROM skill_gaps WHERE id = ?",
                (gap_id,),
            ).fetchone()
            return SkillGapOut(**dict(updated))

    def _build_recommendations(
        self,
        student_id: str,
        gaps: List[SkillGapOut],
    ) -> List[StudyRecommendation]:
        """Cross-reference open/in-progress skill gaps against indexed academic chunks."""
        active_gaps = [g for g in gaps if g.status != "resolved"]
        if not active_gaps:
            return []

        with self.db.session() as conn:
            chunk_rows = conn.execute(
                """
                SELECT d.filename, c.page_or_section, c.content
                FROM academic_chunks c
                JOIN academic_documents d ON d.id = c.doc_id
                WHERE d.student_id = ?
                ORDER BY d.created_at DESC, c.faiss_idx ASC
                """,
                (student_id,),
            ).fetchall()

        recommendations: List[StudyRecommendation] = []
        for gap in active_gaps:
            skill_lower = gap.skill_name.lower()
            # Match whole skill phrase first, then meaningful tokens (>= 3 chars)
            tokens = [t for t in re.findall(r"[a-z0-9\+\.#]+", skill_lower) if len(t) >= 3]
            matched_docs: List[str] = []
            matched_excerpts: List[str] = []

            for chunk in chunk_rows:
                content_lower = chunk["content"].lower()
                is_match = skill_lower in content_lower or (
                    len(tokens) > 1 and all(tok in content_lower for tok in tokens)
                )
                if is_match:
                    doc_ref = f"{chunk['filename']} ({chunk['page_or_section']})"
                    if doc_ref not in matched_docs:
                        matched_docs.append(doc_ref)
                    if len(matched_excerpts) < 2:
                        snippet = chunk["content"][:180].strip()
                        if len(chunk["content"]) > 180:
                            snippet += "..."
                        matched_excerpts.append(f"[{doc_ref}] {snippet}")

            if matched_docs:
                rec_text = (
                    f"Study materials covering '{gap.skill_name}' are already indexed in "
                    f"{', '.join(matched_docs[:3])}. Ask the Academic Assistant targeted questions "
                    f"on these passages to close this {gap.priority}-priority gap."
                )
            else:
                rec_text = (
                    f"No uploaded study materials mention '{gap.skill_name}' yet. "
                    f"Upload lecture notes, textbooks, or documentation on {gap.skill_name} "
                    f"in the Academic Assistant to build grounded study support."
                )

            recommendations.append(
                StudyRecommendation(
                    skill_name=gap.skill_name,
                    priority=gap.priority,
                    status=gap.status,
                    matched_documents=matched_docs[:5],
                    matched_excerpts=matched_excerpts,
                    recommendation=rec_text,
                )
            )
        return recommendations

    def get_profile(self, student_id: str = "default-student") -> SkillProfileOut:
        self.ensure_student(student_id)
        with self.db.session() as conn:
            student = conn.execute(
                "SELECT * FROM students WHERE id = ?",
                (student_id,),
            ).fetchone()
            gap_rows = conn.execute(
                """
                SELECT * FROM skill_gaps
                WHERE student_id = ?
                ORDER BY
                    CASE status WHEN 'open' THEN 0 WHEN 'in_progress' THEN 1 ELSE 2 END,
                    CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                    created_at DESC
                """,
                (student_id,),
            ).fetchall()
            doc_rows = conn.execute(
                """
                SELECT id, student_id, filename, file_type, chunk_count, created_at
                FROM academic_documents
                WHERE student_id = ?
                ORDER BY created_at DESC
                """,
                (student_id,),
            ).fetchall()

        gaps = [SkillGapOut(**dict(r)) for r in gap_rows]
        docs = [AcademicDocumentOut(**dict(r)) for r in doc_rows]
        recommendations = self._build_recommendations(student_id, gaps)

        return SkillProfileOut(
            student_id=student["id"],
            name=student["name"],
            target_roles=json.loads(student["target_roles_json"]),
            known_skills=json.loads(student["skills_json"]),
            skill_gaps=gaps,
            academic_documents=docs,
            recommendations=recommendations,
            updated_at=student["updated_at"],
        )
