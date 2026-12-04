from __future__ import annotations

from app.db.database import Database
from app.services.skill_profile import SkillProfileService


class CareerMentorAgent:
    """Agent 3 Scaffold: AI Career Mentor & Placement Assistant (Section 7.2).

    TODO (Collaborator):
    1. Define Pydantic request/response models in `app/db/models.py` (e.g. CareerRoadmapRequest, CareerRoadmapResponse).
    2. Use `self.skill_profile.get_profile(student_id)` to read known skills, target roles, and skill gaps.
    3. Call `self.gemini.generate_structured(...)` to recommend roles, learning priorities, and practical projects.
    4. Persist generated roadmaps in SQLite if needed and implement the endpoints in `app/routers/career.py`.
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
            "module": "career_mentor",
            "title": "AI Career Mentor & Placement Assistant",
            "status": "coming_soon",
            "implemented": False,
            "message": "Scaffold ready. Implement generate_roadmap() in app/agents/career_mentor.py.",
        }
