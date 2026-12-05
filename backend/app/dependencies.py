from __future__ import annotations

from dataclasses import dataclass, field

from fastapi import Request

from app.agents.academic_rag import AcademicRAGAgent
from app.agents.career_mentor import CareerMentorAgent
from app.agents.interview_simulator import InterviewSimulatorAgent
from app.agents.resume_analyzer import ResumeAnalyzerAgent
from app.config import BACKEND_DIR, Settings, get_settings
from app.db.database import Database
from app.services.auth import AuthService
from app.services.gemini_client import create_llm_client
from app.services.skill_profile import SkillProfileService


def _current_env_mtime_ns() -> int:
    env_file = BACKEND_DIR / ".env"
    return env_file.stat().st_mtime_ns if env_file.exists() else 0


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
    _has_gemini_override: bool = False
    _env_mtime_ns: int = field(default_factory=_current_env_mtime_ns)

    def sync_env_if_changed(self) -> None:
        """Hot-reload backend/.env when modified on disk so users don't have to restart."""
        if self._has_gemini_override:
            return
        latest_mtime = _current_env_mtime_ns()
        if latest_mtime == self._env_mtime_ns:
            return
        self._env_mtime_ns = latest_mtime
        new_settings = get_settings()
        new_client = create_llm_client(new_settings)
        self.settings = new_settings
        self.gemini = new_client
        self.academic_agent.gemini = new_client
        self.resume_agent.gemini = new_client
        self.career_mentor_agent.gemini = new_client
        self.interview_agent.gemini = new_client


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
        _has_gemini_override=gemini_override is not None,
    )


def get_container(request: Request) -> AppContainer:
    container: AppContainer = request.app.state.container
    container.sync_env_if_changed()
    return container
