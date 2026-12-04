from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request

from app.agents.academic_rag import AcademicRAGAgent
from app.agents.career_mentor import CareerMentorAgent
from app.agents.interview_simulator import InterviewSimulatorAgent
from app.agents.resume_analyzer import ResumeAnalyzerAgent
from app.config import Settings
from app.db.database import Database
from app.services.auth import AuthService
from app.services.gemini_client import create_llm_client
from app.services.skill_profile import SkillProfileService


@dataclass
class AppContainer:
    """Holds shared backend singletons for FastAPI request handlers."""

    settings: Settings
    db: Database
    auth: AuthService
    gemini: object
    skill_profile: SkillProfileService
    academic_agent: AcademicRAGAgent
    resume_agent: ResumeAnalyzerAgent
    career_mentor_agent: CareerMentorAgent
    interview_agent: InterviewSimulatorAgent


def build_container(
    settings: Settings,
    gemini_override: object | None = None,
) -> AppContainer:
    settings.ensure_directories()
    db = Database(settings.database_path)
    db.init_db(
        default_student_id=settings.default_student_id,
        default_student_name=settings.default_student_name,
    )
    auth = AuthService(db=db)
    gemini = gemini_override or create_llm_client(settings)
    skill_profile = SkillProfileService(db=db)
    academic_agent = AcademicRAGAgent(
        db=db,
        gemini=gemini,
        skill_profile=skill_profile,
        storage_dir=settings.storage_dir,
        faiss_index_dir=settings.faiss_index_dir,
        embedding_dim=settings.embedding_dim,
    )
    resume_agent = ResumeAnalyzerAgent(
        db=db,
        gemini=gemini,
        skill_profile=skill_profile,
    )
    career_mentor_agent = CareerMentorAgent(
        db=db,
        gemini=gemini,
        skill_profile=skill_profile,
    )
    interview_agent = InterviewSimulatorAgent(
        db=db,
        gemini=gemini,
        skill_profile=skill_profile,
    )
    return AppContainer(
        settings=settings,
        db=db,
        auth=auth,
        gemini=gemini,
        skill_profile=skill_profile,
        academic_agent=academic_agent,
        resume_agent=resume_agent,
        career_mentor_agent=career_mentor_agent,
        interview_agent=interview_agent,
    )


def get_container(request: Request) -> AppContainer:
    return request.app.state.container
