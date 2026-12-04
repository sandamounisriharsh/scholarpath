from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile

from app.db.models import (
    AcademicAskRequest,
    AcademicAskResponse,
    AcademicDocumentOut,
    AcademicUploadResponse,
)
from app.dependencies import AppContainer, get_container

router = APIRouter(prefix="/api/academic", tags=["Academic Assistant"])


@router.post("/upload", response_model=AcademicUploadResponse)
async def upload_academic_document(
    file: UploadFile = File(...),
    student_id: str = Form(default="default-student"),
    container: AppContainer = Depends(get_container),
) -> AcademicUploadResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Uploaded file must have a filename.")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        doc = container.academic_agent.ingest_document(
            filename=file.filename,
            data=data,
            student_id=student_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return AcademicUploadResponse(
        document=doc,
        message=f"Indexed {doc.chunk_count} searchable chunks from '{doc.filename}'.",
    )


@router.get("/documents", response_model=List[AcademicDocumentOut])
def list_academic_documents(
    student_id: str = Query(default="default-student"),
    container: AppContainer = Depends(get_container),
) -> List[AcademicDocumentOut]:
    return container.academic_agent.list_documents(student_id=student_id)


@router.delete("/documents/{doc_id}")
def delete_academic_document(
    doc_id: str,
    container: AppContainer = Depends(get_container),
) -> dict:
    deleted = container.academic_agent.delete_document(doc_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")
    return {"deleted": True, "doc_id": doc_id}


@router.post("/ask", response_model=AcademicAskResponse)
def ask_academic_assistant(
    payload: AcademicAskRequest,
    container: AppContainer = Depends(get_container),
) -> AcademicAskResponse:
    try:
        return container.academic_agent.ask_question(
            question=payload.question,
            student_id=payload.student_id,
            top_k=payload.top_k,
            previous_interaction_id=payload.previous_interaction_id,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
