from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.db.models import (
    ProfileUpdateRequest,
    SkillGapOut,
    SkillGapUpdateRequest,
    SkillProfileOut,
)
from app.dependencies import AppContainer, get_container

router = APIRouter(prefix="/api/profile", tags=["Shared Student Skill Profile"])


@router.get("", response_model=SkillProfileOut)
def get_skill_profile(
    student_id: str = Query(default="default-student"),
    container: AppContainer = Depends(get_container),
) -> SkillProfileOut:
    return container.skill_profile.get_profile(student_id=student_id)


@router.put("", response_model=SkillProfileOut)
def update_skill_profile(
    payload: ProfileUpdateRequest,
    student_id: str = Query(default="default-student"),
    container: AppContainer = Depends(get_container),
) -> SkillProfileOut:
    return container.skill_profile.update_profile(
        student_id=student_id,
        name=payload.name,
        target_roles=payload.target_roles,
        known_skills=payload.known_skills,
    )


@router.patch("/gaps/{gap_id}", response_model=SkillGapOut)
def update_skill_gap_status(
    gap_id: str,
    payload: SkillGapUpdateRequest,
    container: AppContainer = Depends(get_container),
) -> SkillGapOut:
    updated = container.skill_profile.update_gap_status(gap_id=gap_id, status=payload.status)
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Skill gap '{gap_id}' not found.")
    return updated
