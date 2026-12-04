from __future__ import annotations

from app.agents.resume_analyzer import run_ats_checks
from tests.conftest import make_sample_docx


def test_run_ats_checks_flags_missing_contact_and_sections():
    warnings = run_ats_checks("Short text without headers.", page_or_section_count=1, file_type="txt")
    joined = " ".join(warnings)
    assert "low extractable text" in joined.lower()
    assert "email" in joined.lower()
    assert "Experience / Projects" in joined
    assert "Education" in joined
    assert "Skills" in joined


def test_run_ats_checks_passes_well_structured_resume():
    good_resume = (
        "Alex Student\n"
        "alex.student@example.edu | +1-555-234-5678\n\n"
        "EDUCATION\nB.S. in Computer Science, State University, 2026\n\n"
        "EXPERIENCE\nSoftware Engineering Intern — Built FastAPI microservices and SQLite tools.\n"
        "Implemented automated test suites using pytest and structured logging across services.\n\n"
        "SKILLS\nPython, FastAPI, React, SQL, Docker, Git"
    )
    warnings = run_ats_checks(good_resume, page_or_section_count=1, file_type="docx")
    assert warnings == []


def test_resume_analyze_endpoint_and_history(test_client):
    resume_bytes = make_sample_docx(
        [
            "alex.student@example.edu | +1 555-234-5678",
            "Education: B.S. Computer Science",
            "Experience: Worked on backend APIs with Python and SQL.",
            "Skills: Python, SQL, FastAPI, Git",
        ],
        heading="Resume",
    )
    res = test_client.post(
        "/api/resume/analyze",
        files={
            "file": (
                "alex_resume.docx",
                resume_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={
            "job_title": "Backend Engineer",
            "jd_text": "Looking for a Backend Engineer with Python, FastAPI, SQL, Kubernetes, and GraphQL.",
        },
    )
    assert res.status_code == 200
    report = res.json()
    assert report["job_fit_score"] == 78
    assert report["job_title"] == "Backend Engineer"
    assert len(report["matched_skills"]) == 2
    assert len(report["missing_skills"]) == 2
    assert report["bullet_rewrites"][0]["original_bullet"] == "Worked on backend APIs with Python."

    history_res = test_client.get("/api/resume/history")
    assert history_res.status_code == 200
    history = history_res.json()
    assert len(history) == 1
    assert history[0]["id"] == report["id"]

    detail_res = test_client.get(f"/api/resume/{report['id']}")
    assert detail_res.status_code == 200
    assert detail_res.json()["id"] == report["id"]
