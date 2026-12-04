from __future__ import annotations

import logging
from pathlib import Path
import re
import threading
from typing import Dict, List, Optional, Tuple
import uuid

import numpy as np

try:
    import faiss  # type: ignore

    HAS_FAISS = True
except (ImportError, OSError):  # e.g., _swigfaiss.pyd blocked by Application Control
    faiss = None
    HAS_FAISS = False

from app.db.database import Database, utc_now_iso
from app.db.models import (
    AcademicAskResponse,
    AcademicDocumentOut,
    CitationItem,
)
from app.services.document_parser import (
    SUPPORTED_ACADEMIC_EXTENSIONS,
    chunk_sections,
    extract_sections,
)
from app.services.gemini_client import GeminiClientWrapper
from app.services.skill_profile import SkillProfileService

logger = logging.getLogger(__name__)


ACADEMIC_SYSTEM_INSTRUCTION = """You are SkillBridge AI's Academic AI Assistant.
Your task is to help students understand their uploaded study materials accurately and clearly.

STRICT GROUNDING RULES:
1. Answer ONLY using the provided retrieved context passages from the student's uploaded documents.
2. Cite your sources inline after each claim using the exact format [filename, page_or_section] (e.g., [os_notes.pdf, p. 4]).
3. If the retrieved passages do not contain enough information to answer all or part of the question, explicitly state what is not covered in the uploaded materials. Do NOT invent or extrapolate unsupported facts.

READABILITY & FORMATTING RULES:
- Use clean Markdown with short, scannable sections and generous spacing:
  - Start with `### Direct Answer` (1-2 clear sentences summarizing the answer).
  - Follow with `### Key Details` using concise bullet points (`- **Topic:** explanation [filename, page_or_section]`). Keep each bullet to 1-2 sentences.
  - Add `### Not Covered in Uploads` ONLY if part of the question is missing from the retrieved passages.
- Avoid long dense paragraphs or walls of text; prefer plain, student-friendly language."""


class NumpyFlatIPIndex:
    """API-compatible inner-product vector index fallback when native FAISS DLL is blocked."""

    def __init__(self, dim: int) -> None:
        self.d = dim
        self._vectors = np.empty((0, dim), dtype=np.float32)

    @property
    def ntotal(self) -> int:
        return int(self._vectors.shape[0])

    def add(self, vectors: np.ndarray) -> None:
        arr = np.asarray(vectors, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        if arr.shape[1] != self.d:
            raise ValueError(f"Expected dim {self.d}, got {arr.shape[1]}")
        self._vectors = np.vstack([self._vectors, arr]) if self.ntotal > 0 else arr.copy()

    def reconstruct(self, idx: int) -> np.ndarray:
        return self._vectors[idx].copy()

    def search(self, query: np.ndarray, k: int) -> Tuple[np.ndarray, np.ndarray]:
        if self.ntotal == 0 or k <= 0:
            return np.empty((1, 0), dtype=np.float32), np.empty((1, 0), dtype=np.int64)
        q = np.asarray(query, dtype=np.float32)
        if q.ndim == 1:
            q = q.reshape(1, -1)
        sims = q @ self._vectors.T
        top_k = min(k, self.ntotal)
        order = np.argsort(-sims[0])[:top_k]
        return sims[:, order], order.reshape(1, -1).astype(np.int64)


class AcademicRAGAgent:
    """Agent 1: Document chunking, FAISS indexing, and strictly grounded RAG Q&A."""

    def __init__(
        self,
        db: Database,
        gemini: GeminiClientWrapper,
        skill_profile: SkillProfileService,
        storage_dir: str,
        faiss_index_dir: str,
        embedding_dim: int = 768,
    ) -> None:
        self.db = db
        self.gemini = gemini
        self.skill_profile = skill_profile
        self.storage_dir = Path(storage_dir)
        self.faiss_index_dir = Path(faiss_index_dir)
        self.embedding_dim = embedding_dim
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.faiss_index_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self.vector_backend = "faiss" if HAS_FAISS else "numpy_fallback"
        if not HAS_FAISS:
            logger.warning("Native FAISS unavailable; using NumpyFlatIPIndex fallback.")

    def _index_path(self, student_id: str) -> Path:
        safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", student_id)
        ext = "index" if HAS_FAISS else "npy"
        return self.faiss_index_dir / f"{safe_id}.{ext}"

    def _new_index(self, dim: Optional[int] = None):
        resolved_dim = dim or self.embedding_dim
        if HAS_FAISS:
            return faiss.IndexFlatIP(resolved_dim)
        return NumpyFlatIPIndex(resolved_dim)

    def _load_or_create_index(self, student_id: str, dim: Optional[int] = None):
        path = self._index_path(student_id)
        if path.exists():
            if HAS_FAISS:
                return faiss.read_index(str(path))
            arr = np.load(str(path))
            idx = NumpyFlatIPIndex(int(arr.shape[1]) if arr.ndim == 2 and arr.size > 0 else (dim or self.embedding_dim))
            if arr.ndim == 2 and arr.shape[0] > 0:
                idx.add(arr)
            return idx
        return self._new_index(dim)

    def _save_index(self, student_id: str, index) -> None:
        path = self._index_path(student_id)
        if HAS_FAISS:
            faiss.write_index(index, str(path))
        else:
            np.save(str(path), index._vectors)

    def get_index_stats(self, student_id: str = "default-student") -> Dict[str, object]:
        with self._lock:
            index = self._load_or_create_index(student_id)
            return {
                "indexed_vectors": int(index.ntotal),
                "dimension": int(index.d),
                "backend": self.vector_backend,
            }

    def ingest_document(
        self,
        filename: str,
        data: bytes,
        student_id: str = "default-student",
    ) -> AcademicDocumentOut:
        ext = Path(filename).suffix.lower()
        if ext not in SUPPORTED_ACADEMIC_EXTENSIONS:
            raise ValueError(
                f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(SUPPORTED_ACADEMIC_EXTENSIONS))}"
            )

        self.skill_profile.ensure_student(student_id)
        file_type, sections = extract_sections(filename, data)
        chunks = chunk_sections(sections, chunk_size=800, chunk_overlap=150)
        if not chunks:
            raise ValueError(
                f"No extractable text found in '{filename}'. If this is a scanned PDF, please run OCR first."
            )

        embeddings = self.gemini.embed_texts(
            [c.content for c in chunks],
            title=filename,
            task_type="document",
        )
        vectors = np.array(embeddings, dtype=np.float32)
        if vectors.ndim != 2 or vectors.shape[0] != len(chunks):
            raise RuntimeError("Embedding output shape mismatch.")

        doc_id = str(uuid.uuid4())
        now = utc_now_iso()

        student_storage = self.storage_dir / re.sub(r"[^a-zA-Z0-9_-]", "_", student_id)
        student_storage.mkdir(parents=True, exist_ok=True)
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", Path(filename).name)
        (student_storage / f"{doc_id}_{safe_name}").write_bytes(data)

        with self._lock:
            index = self._load_or_create_index(student_id, dim=int(vectors.shape[1]))
            if index.d != vectors.shape[1]:
                raise RuntimeError(
                    f"Vector index dimension mismatch: existing index has dim={index.d}, got {vectors.shape[1]}."
                )
            start_idx = int(index.ntotal)
            index.add(vectors)
            self._save_index(student_id, index)

            with self.db.session() as conn:
                conn.execute(
                    """
                    INSERT INTO academic_documents (id, student_id, filename, file_type, chunk_count, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (doc_id, student_id, Path(filename).name, file_type, len(chunks), now),
                )
                for offset, chunk in enumerate(chunks):
                    conn.execute(
                        """
                        INSERT INTO academic_chunks (id, doc_id, faiss_idx, page_or_section, content)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            doc_id,
                            start_idx + offset,
                            chunk.page_or_section,
                            chunk.content,
                        ),
                    )

        return AcademicDocumentOut(
            id=doc_id,
            student_id=student_id,
            filename=Path(filename).name,
            file_type=file_type,
            chunk_count=len(chunks),
            created_at=now,
        )

    def list_documents(self, student_id: str = "default-student") -> List[AcademicDocumentOut]:
        with self.db.session() as conn:
            rows = conn.execute(
                """
                SELECT id, student_id, filename, file_type, chunk_count, created_at
                FROM academic_documents
                WHERE student_id = ?
                ORDER BY created_at DESC
                """,
                (student_id,),
            ).fetchall()
        return [AcademicDocumentOut(**dict(r)) for r in rows]

    def delete_document(self, doc_id: str) -> bool:
        with self._lock:
            with self.db.session() as conn:
                doc_row = conn.execute(
                    "SELECT id, student_id, filename FROM academic_documents WHERE id = ?",
                    (doc_id,),
                ).fetchone()
                if doc_row is None:
                    return False

                student_id = doc_row["student_id"]
                conn.execute("DELETE FROM academic_chunks WHERE doc_id = ?", (doc_id,))
                conn.execute("DELETE FROM academic_documents WHERE id = ?", (doc_id,))

                remaining = conn.execute(
                    """
                    SELECT c.id, c.faiss_idx
                    FROM academic_chunks c
                    JOIN academic_documents d ON d.id = c.doc_id
                    WHERE d.student_id = ?
                    ORDER BY c.faiss_idx ASC
                    """,
                    (student_id,),
                ).fetchall()

                index_path = self._index_path(student_id)
                if not remaining:
                    if index_path.exists():
                        self._save_index(student_id, self._new_index())
                elif index_path.exists():
                    old_index = self._load_or_create_index(student_id)
                    dim = int(old_index.d)
                    reconstructed = []
                    for new_idx, chunk_row in enumerate(remaining):
                        old_idx = int(chunk_row["faiss_idx"])
                        if 0 <= old_idx < old_index.ntotal:
                            vec = old_index.reconstruct(old_idx)
                            reconstructed.append(vec)
                            conn.execute(
                                "UPDATE academic_chunks SET faiss_idx = ? WHERE id = ?",
                                (new_idx, chunk_row["id"]),
                            )
                    new_index = self._new_index(dim)
                    if reconstructed:
                        new_index.add(np.vstack(reconstructed).astype(np.float32))
                    self._save_index(student_id, new_index)

        student_storage = self.storage_dir / re.sub(r"[^a-zA-Z0-9_-]", "_", student_id)
        if student_storage.exists():
            for file_path in student_storage.glob(f"{doc_id}_*"):
                file_path.unlink(missing_ok=True)
        return True

    def ask_question(
        self,
        question: str,
        student_id: str = "default-student",
        top_k: int = 5,
        previous_interaction_id: Optional[str] = None,
    ) -> AcademicAskResponse:
        with self._lock:
            index = self._load_or_create_index(student_id)
            ntotal = int(index.ntotal)

        if ntotal == 0:
            return AcademicAskResponse(
                answer=(
                    "No study materials have been uploaded and indexed yet. "
                    "Please upload a PDF, DOCX, TXT, or Markdown file first so I can answer with grounded citations."
                ),
                citations=[],
                interaction_id=None,
                covered_in_materials=False,
            )

        query_vec = np.array(
            [self.gemini.embed_text(question, task_type="query")],
            dtype=np.float32,
        )

        with self._lock:
            index = self._load_or_create_index(student_id)
            k = min(top_k, int(index.ntotal))
            scores, indices = index.search(query_vec, k)

        hits = [
            (int(idx), float(score))
            for idx, score in zip(indices[0], scores[0])
            if idx >= 0
        ]
        if not hits:
            return AcademicAskResponse(
                answer="No relevant passages were found in your uploaded study materials for this question.",
                citations=[],
                interaction_id=None,
                covered_in_materials=False,
            )

        faiss_ids = [h[0] for h in hits]
        placeholders = ",".join("?" for _ in faiss_ids)
        with self.db.session() as conn:
            rows = conn.execute(
                f"""
                SELECT c.id, c.doc_id, c.faiss_idx, c.page_or_section, c.content, d.filename
                FROM academic_chunks c
                JOIN academic_documents d ON d.id = c.doc_id
                WHERE d.student_id = ? AND c.faiss_idx IN ({placeholders})
                """,
                [student_id, *faiss_ids],
            ).fetchall()

        row_by_faiss_idx = {int(r["faiss_idx"]): r for r in rows}

        citations: List[CitationItem] = []
        context_blocks: List[str] = []
        for rank, (faiss_idx, score) in enumerate(hits, start=1):
            row = row_by_faiss_idx.get(faiss_idx)
            if row is None:
                continue
            excerpt = row["content"][:240].strip()
            if len(row["content"]) > 240:
                excerpt += "..."
            citations.append(
                CitationItem(
                    doc_id=row["doc_id"],
                    filename=row["filename"],
                    chunk_index=faiss_idx,
                    page_or_section=row["page_or_section"],
                    score=round(score, 4),
                    excerpt=excerpt,
                )
            )
            context_blocks.append(
                f"[Source {rank}: {row['filename']}, {row['page_or_section']}, chunk {faiss_idx}]\n{row['content']}"
            )

        if not context_blocks:
            return AcademicAskResponse(
                answer="Unable to retrieve chunk text from the database for your uploaded materials.",
                citations=[],
                interaction_id=None,
                covered_in_materials=False,
            )

        prompt = (
            "RETRIEVED STUDY MATERIAL CONTEXT:\n"
            + "\n\n---\n\n".join(context_blocks)
            + f"\n\nSTUDENT QUESTION:\n{question}\n\n"
            "Provide a clear, accurate answer grounded strictly in the retrieved passages above, "
            "and cite sources inline as [filename, page_or_section]."
        )

        answer, interaction_id = self.gemini.generate_text(
            prompt=prompt,
            system_instruction=ACADEMIC_SYSTEM_INSTRUCTION,
            previous_interaction_id=previous_interaction_id,
            temperature=0.2,
        )

        low_coverage_phrases = (
            "not covered in the uploaded",
            "do not contain",
            "does not contain",
            "not mentioned in the provided",
            "no information in the provided",
        )
        covered = not any(phrase in answer.lower() for phrase in low_coverage_phrases)

        return AcademicAskResponse(
            answer=answer,
            citations=citations,
            interaction_id=interaction_id,
            covered_in_materials=covered,
        )
