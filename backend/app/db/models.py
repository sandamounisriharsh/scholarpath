from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class AcademicDocumentOut(BaseModel):
    id: str
    student_id: str
    filename: str
    file_type: str
    chunk_count: int
    created_at: str


class AcademicUploadResponse(BaseModel):
    document: AcademicDocumentOut
    message: str


class CitationItem(BaseModel):
    doc_id: str
    filename: str
    chunk_index: int
    page_or_section: str
    score: float
    excerpt: str


class AcademicAskRequest(BaseModel):
    question: str = Field(..., min_length=1, description="Student question grounded in uploaded materials.")
    student_id: str = "default-student"
    top_k: int = Field(default=5, ge=1, le=15)
    previous_interaction_id: Optional[str] = None


class AcademicAskResponse(BaseModel):
    answer: str
    citations: List[CitationItem]
    interaction_id: Optional[str] = None
    covered_in_materials: bool = True


class ScoreBreakdown(BaseModel):
    skills_match: int = Field(..., ge=0, le=100, description="How well candidate skills match JD requirements (0-100).")
    experience_relevance: int = Field(..., ge=0, le=100, description="Relevance of projects and experience to the role (0-100).")
    ats_readiness: int = Field(..., ge=0, le=100, description="Resume structure, section clarity, and ATS compatibility (0-100).")


class SkillItem(BaseModel):
    skill: str = Field(..., description="Skill or competency name.")
    importance: Literal["high", "medium", "low"] = Field(..., description="Importance in the target job description.")
    evidence_or_note: str = Field(..., description="Brief evidence from resume or why it is needed in JD.")


class BulletRewrite(BaseModel):
    original_bullet: str = Field(..., description="Exact or closely quoted bullet/sentence from the student's resume.")
    suggested_rewrite: str = Field(
        ...,
        description="Clearer, ATS-friendly rewrite preserving ONLY the student's actual experience without inventing metrics or tools.",
    )
    reason: str = Field(..., description="Why this rewrite improves clarity or job alignment.")


class ResumeLLMReport(BaseModel):
    """Strict structured output schema for Gemini resume analysis."""

    job_fit_score: int = Field(..., ge=0, le=100, description="Overall job fit estimate from 0 to 100.")
    score_breakdown: ScoreBreakdown
    matched_skills: List[SkillItem] = Field(default_factory=list)
    missing_skills: List[SkillItem] = Field(default_factory=list)
    keyword_recommendations: List[str] = Field(default_factory=list)
    ats_warnings: List[str] = Field(default_factory=list)
    bullet_rewrites: List[BulletRewrite] = Field(default_factory=list)
    summary: str = Field(..., description="Concise 2-3 sentence overall evaluation.")


class ResumeAnalysisResponse(BaseModel):
    id: str
    student_id: str
    resume_filename: str
    job_title: str
    semantic_similarity: float
    job_fit_score: int
    score_breakdown: ScoreBreakdown
    matched_skills: List[SkillItem]
    missing_skills: List[SkillItem]
    keyword_recommendations: List[str]
    ats_warnings: List[str]
    bullet_rewrites: List[BulletRewrite]
    summary: str
    created_at: str


class ResumeHistoryItem(BaseModel):
    id: str
    resume_filename: str
    job_title: str
    fit_score: float
    created_at: str


class SkillGapOut(BaseModel):
    id: str
    student_id: str
    skill_name: str
    priority: str
    source_analysis_id: Optional[str] = None
    status: Literal["open", "in_progress", "resolved"]
    created_at: str


class StudyRecommendation(BaseModel):
    skill_name: str
    priority: str
    status: str
    matched_documents: List[str] = Field(default_factory=list)
    matched_excerpts: List[str] = Field(default_factory=list)
    recommendation: str


class SkillProfileOut(BaseModel):
    student_id: str
    name: str
    target_roles: List[str]
    known_skills: List[str]
    skill_gaps: List[SkillGapOut]
    academic_documents: List[AcademicDocumentOut]
    recommendations: List[StudyRecommendation]
    updated_at: str


class SkillGapUpdateRequest(BaseModel):
    status: Literal["open", "in_progress", "resolved"]


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = None
    target_roles: Optional[List[str]] = None
    known_skills: Optional[List[str]] = None


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    email: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    student_id: str
    created_at: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
