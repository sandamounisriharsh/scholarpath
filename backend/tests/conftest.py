from __future__ import annotations

import hashlib
import io
import math
import re
from typing import List, Optional, Tuple, Type, TypeVar

from xml.sax.saxutils import escape
import zipfile

from fastapi.testclient import TestClient
from pydantic import BaseModel
import pytest

try:
    from docx import Document as DocxDocument  # type: ignore
except ImportError:
    DocxDocument = None

from app.config import Settings
from app.db.models import (
    BulletRewrite,
    ResumeLLMReport,
    ScoreBreakdown,
    SkillItem,
)
from app.main import create_app

T = TypeVar("T", bound=BaseModel)


def deterministic_embedding(text: str, dim: int = 768) -> List[float]:
    """Produce a deterministic normalized vector where shared tokens yield high cosine similarity."""
    vec = [0.0] * dim
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    if not tokens:
        vec[0] = 1.0
        return vec
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class MockGeminiClient:
    """Offline deterministic Gemini mock for unit & FastAPI integration tests."""

    def __init__(self, embedding_dim: int = 768) -> None:
        self.embedding_dim = embedding_dim
        self.calls: List[dict] = []

    def generate_text(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        previous_interaction_id: Optional[str] = None,
        temperature: float = 0.2,
    ) -> Tuple[str, Optional[str]]:
        self.calls.append(
            {
                "method": "generate_text",
                "prompt": prompt,
                "previous_interaction_id": previous_interaction_id,
            }
        )
        question_part = prompt.split("STUDENT QUESTION:")[-1].lower()
        if "virtual memory" in question_part:
            return (
                "Virtual memory separates logical addresses from physical frames using paging [os_notes.md, Paging].",
                "interaction-mock-1",
            )
        if "quantum teleportation" in question_part:
            return (
                "This topic is not covered in the uploaded study materials.",
                "interaction-mock-2",
            )
        return (
            "Grounded summary based on the retrieved study passages [study_guide.txt, Document].",
            "interaction-mock-3",
        )

    def generate_structured(
        self,
        prompt: str,
        response_model: Type[T],
        system_instruction: Optional[str] = None,
        temperature: float = 0.1,
    ) -> T:
        self.calls.append({"method": "generate_structured", "prompt": prompt})
        if response_model is ResumeLLMReport:
            report = ResumeLLMReport(
                job_fit_score=78,
                score_breakdown=ScoreBreakdown(
                    skills_match=76,
                    experience_relevance=82,
                    ats_readiness=75,
                ),
                matched_skills=[
                    SkillItem(
                        skill="Python",
                        importance="high",
                        evidence_or_note="Built FastAPI microservices in Python.",
                    ),
                    SkillItem(
                        skill="SQL",
                        importance="medium",
                        evidence_or_note="Designed SQLite and PostgreSQL schemas.",
                    ),
                ],
                missing_skills=[
                    SkillItem(
                        skill="Kubernetes",
                        importance="high",
                        evidence_or_note="Required for container orchestration in the JD.",
                    ),
                    SkillItem(
                        skill="GraphQL",
                        importance="low",
                        evidence_or_note="Listed as a preferred API technology.",
                    ),
                ],
                keyword_recommendations=["Kubernetes", "CI/CD", "FastAPI"],
                ats_warnings=["Consider using standard single-column section headers."],
                bullet_rewrites=[
                    BulletRewrite(
                        original_bullet="Worked on backend APIs with Python.",
                        suggested_rewrite="Developed backend REST APIs using Python based on project requirements.",
                        reason="Uses clearer action verb while preserving only stated experience without inventing metrics.",
                    )
                ],
                summary="Strong Python and SQL foundation; adding Kubernetes deployment experience will boost role alignment.",
            )
            return report  # type: ignore[return-value]
        raise NotImplementedError(f"Unexpected schema {response_model}")

    def embed_text(
        self,
        text: str,
        title: Optional[str] = None,
        task_type: str = "document",
    ) -> List[float]:
        return deterministic_embedding(text, dim=self.embedding_dim)

    def embed_texts(
        self,
        texts: List[str],
        title: Optional[str] = None,
        task_type: str = "document",
    ) -> List[List[float]]:
        return [self.embed_text(t, title=title, task_type=task_type) for t in texts]


def make_sample_docx(paragraphs: List[str], heading: str = "Experience") -> bytes:
    if DocxDocument is not None:
        doc = DocxDocument()
        doc.add_heading(heading, level=1)
        for p in paragraphs:
            doc.add_paragraph(p)
        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()

    body_xml = [
        f'<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>{escape(heading)}</w:t></w:r></w:p>'
    ]
    for p in paragraphs:
        body_xml.append(f"<w:p><w:r><w:t>{escape(p)}</w:t></w:r></w:p>")
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(body_xml)}</w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", doc_xml)
    return buf.getvalue()


@pytest.fixture
def test_client(tmp_path) -> TestClient:
    settings = Settings(
        gemini_api_key="test-key",
        database_path=str(tmp_path / "test.db"),
        storage_dir=str(tmp_path / "storage"),
        faiss_index_dir=str(tmp_path / "faiss"),
        embedding_dim=768,
    )
    mock_gemini = MockGeminiClient(embedding_dim=768)
    app = create_app(settings=settings, gemini_override=mock_gemini)  # type: ignore[arg-type]
    with TestClient(app) as client:
        yield client
