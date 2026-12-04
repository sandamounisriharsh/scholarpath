from __future__ import annotations

from app.db.database import Database
from app.services.skill_profile import SkillProfileService


class InterviewSimulatorAgent:
    """Agent 4 Scaffold: AI Interview Simulator (Section 7.4).

    TODO (Collaborator):
    1. Define Pydantic schemas in `app/db/models.py` (e.g. InterviewStartRequest, InterviewAnswerRequest, InterviewEvaluation).
    2. Add SQLite tables in `app/db/database.py` if persisting multi-turn interview sessions and scores.
    3. Use `self.skill_profile.get_profile(student_id)` and recent resume analyses to tailor questions to the candidate's projects and target role.
    4. Use `self.gemini.generate_structured(...)` to grade correctness, technical depth, relevance, and clarity, then adapt follow-up questions.
    5. Wire endpoints in `app/routers/interview.py` and feed identified weak areas back into `skill_gaps` via `self.skill_profile`.
    """

    def __init__(
        self,
        db: Database,
        gemini: object,
        skill_profile: SkillProfileService,
    ) -> None:
        self.db = db
        self.gemini = gemini
        self.skill_profile = skill_profile

    def get_status(self) -> dict:
        return {
            "module": "interview_simulator",
            "title": "AI Interview Simulator",
            "status": "coming_soon",
            "implemented": False,
            "message": "Scaffold ready. Implement start_session() and evaluate_answer() in app/agents/interview_simulator.py.",
        }
