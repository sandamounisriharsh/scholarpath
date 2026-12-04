from __future__ import annotations

from app.services.document_parser import ExtractedSection, chunk_sections, extract_sections
from tests.conftest import make_sample_docx


def test_chunk_sections_preserves_metadata_and_overlap():
    long_text = " ".join(f"word{i}" for i in range(400))
    sections = [ExtractedSection(label="p. 2", text=long_text)]
    chunks = chunk_sections(sections, chunk_size=200, chunk_overlap=40)

    assert len(chunks) > 2
    assert all(c.page_or_section == "p. 2" for c in chunks)
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))


def test_extract_sections_docx_and_markdown():
    docx_bytes = make_sample_docx(
        ["Built REST APIs with FastAPI and SQLite."],
        heading="Backend Architecture",
    )
    file_type, sections = extract_sections("notes.docx", docx_bytes)
    assert file_type == "docx"
    assert sections[0].label == "Backend Architecture"
    assert "FastAPI" in sections[0].text

    md_bytes = b"# Paging\nVirtual memory uses page tables.\n\n## Scheduling\nRound robin uses time quanta."
    md_type, md_sections = extract_sections("os_notes.md", md_bytes)
    assert md_type == "md"
    assert len(md_sections) == 2
    assert md_sections[0].label == "Paging"
    assert md_sections[1].label == "Scheduling"


def test_academic_upload_ask_and_delete_roundtrip(test_client):
    md_content = (
        b"# Paging\n"
        b"Virtual memory maps logical addresses to physical frames using page tables.\n\n"
        b"# Deadlocks\n"
        b"Deadlocks require mutual exclusion, hold and wait, no preemption, and circular wait."
    )
    upload_res = test_client.post(
        "/api/academic/upload",
        files={"file": ("os_notes.md", md_content, "text/markdown")},
        data={"student_id": "default-student"},
    )
    assert upload_res.status_code == 200
    doc = upload_res.json()["document"]
    assert doc["filename"] == "os_notes.md"
    assert doc["chunk_count"] >= 2

    list_res = test_client.get("/api/academic/documents")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    ask_res = test_client.post(
        "/api/academic/ask",
        json={"question": "How does virtual memory work?", "top_k": 3},
    )
    assert ask_res.status_code == 200
    body = ask_res.json()
    assert "Virtual memory" in body["answer"]
    assert body["covered_in_materials"] is True
    assert body["interaction_id"] == "interaction-mock-1"
    assert len(body["citations"]) >= 1
    assert body["citations"][0]["filename"] == "os_notes.md"

    # Follow-up question outside uploaded content
    uncovered_res = test_client.post(
        "/api/academic/ask",
        json={
            "question": "Explain quantum teleportation protocols",
            "previous_interaction_id": body["interaction_id"],
        },
    )
    assert uncovered_res.status_code == 200
    assert uncovered_res.json()["covered_in_materials"] is False

    # Delete document & confirm index pruned
    del_res = test_client.delete(f"/api/academic/documents/{doc['id']}")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True

    health = test_client.get("/health").json()
    assert health["faiss_index"]["indexed_vectors"] == 0
