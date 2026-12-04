from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import AppContainer, get_container

router = APIRouter(prefix="/api/career", tags=["Career Mentor (Agent 3)"])


@router.get("/status")
def get_career_mentor_status(container: AppContainer = Depends(get_container)) -> dict:
    return container.career_mentor_agent.get_status()


@router.post("/roadmap", status_code=501)
def generate_career_roadmap() -> dict:
    """Placeholder endpoint for Agent 3: Career Mentor roadmap generation."""
    raise HTTPException(
        status_code=501,
        detail="Career Mentor agent is not implemented yet. Build it in app/agents/career_mentor.py and app/routers/career.py.",
    )
