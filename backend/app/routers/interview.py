from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import AppContainer, get_container

router = APIRouter(prefix="/api/interview", tags=["Interview Simulator (Agent 4)"])


@router.get("/status")
def get_interview_simulator_status(container: AppContainer = Depends(get_container)) -> dict:
    return container.interview_agent.get_status()


@router.post("/start", status_code=501)
def start_interview_session() -> dict:
    """Placeholder endpoint for Agent 4: start an adaptive interview session."""
    raise HTTPException(
        status_code=501,
        detail="Interview Simulator agent is not implemented yet. Build it in app/agents/interview_simulator.py and app/routers/interview.py.",
    )


@router.post("/answer", status_code=501)
def submit_interview_answer() -> dict:
    """Placeholder endpoint for Agent 4: evaluate candidate answer and generate next question."""
    raise HTTPException(
        status_code=501,
        detail="Interview Simulator agent is not implemented yet. Build it in app/agents/interview_simulator.py and app/routers/interview.py.",
    )
