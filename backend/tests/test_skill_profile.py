from __future__ import annotations

from tests.conftest import make_sample_docx


def test_shared_skill_profile_cross_agent_feedback_loop(test_client):
    # 1. Upload study material covering Kubernetes so the profile can surface a cross-agent match.
    notes = (
        b"# Container Orchestration\n"
        b"Kubernetes manages containerized workloads using pods, deployments, and services."
    )
    up_res = test_client.post(
        "/api/academic/upload",
        files={"file": ("k8s_notes.md", notes, "text/markdown")},
    )
    assert up_res.status_code == 200

    # 2. Run resume analysis that flags Kubernetes (covered in notes) and GraphQL (not covered).
    resume_bytes = make_sample_docx(
        [
            "alex@example.com | +1 555 111 2222",
            "Education: B.Tech CS",
            "Experience: Built Python REST services.",
            "Skills: Python, SQL",
        ],
        heading="Resume",
    )
    analyze_res = test_client.post(
        "/api/resume/analyze",
        files={"file": ("resume.docx", resume_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        data={
            "job_title": "Platform Engineer",
            "jd_text": "Requires Python, SQL, Kubernetes, and GraphQL.",
        },
    )
    assert analyze_res.status_code == 200

    # 3. Verify Shared Skill Profile synced matched skills, target role, gaps, and recommendations.
    profile_res = test_client.get("/api/profile")
    assert profile_res.status_code == 200
    profile = profile_res.json()

    assert "Platform Engineer" in profile["target_roles"]
    assert "Python" in profile["known_skills"]
    gap_names = {g["skill_name"]: g for g in profile["skill_gaps"]}
    assert "Kubernetes" in gap_names
    assert "GraphQL" in gap_names
    assert gap_names["Kubernetes"]["status"] == "open"

    recs_by_skill = {r["skill_name"]: r for r in profile["recommendations"]}
    assert len(recs_by_skill["Kubernetes"]["matched_documents"]) >= 1
    assert "k8s_notes.md" in recs_by_skill["Kubernetes"]["matched_documents"][0]
    assert recs_by_skill["GraphQL"]["matched_documents"] == []

    # 4. Update gap status via PATCH endpoint.
    k8s_gap_id = gap_names["Kubernetes"]["id"]
    patch_res = test_client.patch(
        f"/api/profile/gaps/{k8s_gap_id}",
        json={"status": "resolved"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "resolved"

    # 5. Update student name / target roles via PUT endpoint.
    put_res = test_client.put(
        "/api/profile",
        json={"name": "Priya Verma"},
    )
    assert put_res.status_code == 200
    assert put_res.json()["name"] == "Priya Verma"
