from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile

from app.db.models import ResumeAnalysisResponse, ResumeHistoryItem
from app.dependencies import AppContainer, get_container

router = APIRouter(prefix="/api/resume", tags=["Resume & Job-Fit Analyzer"])


@router.post("/analyze", response_model=ResumeAnalysisResponse)
async def analyze_resume(
    file: UploadFile = File(...),
    job_title: str = Form(default="Target Role"),
    jd_text: str = Form(...),
    student_id: str = Form(default="default-student"),
    container: AppContainer = Depends(get_container),
) -> ResumeAnalysisResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Resume file must have a filename.")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded resume file is empty.")

    try:
        return container.resume_agent.analyze_resume(
            resume_filename=file.filename,
            resume_bytes=data,
            job_title=job_title,
            jd_text=jd_text,
            student_id=student_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/history", response_model=List[ResumeHistoryItem])
def get_resume_history(
    student_id: str = Query(default="default-student"),
    container: AppContainer = Depends(get_container),
) -> List[ResumeHistoryItem]:
    return container.resume_agent.list_history(student_id=student_id)


@router.get("/{analysis_id}", response_model=ResumeAnalysisResponse)
def get_resume_analysis(
    analysis_id: str,
    container: AppContainer = Depends(get_container),
) -> ResumeAnalysisResponse:
    report = container.resume_agent.get_analysis(analysis_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"Analysis '{analysis_id}' not found.")
    return report
