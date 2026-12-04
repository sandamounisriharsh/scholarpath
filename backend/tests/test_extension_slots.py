from __future__ import annotations


def test_agent_3_and_4_extension_slots(test_client):
    career_status = test_client.get("/api/career/status")
    assert career_status.status_code == 200
    assert career_status.json()["module"] == "career_mentor"
    assert career_status.json()["implemented"] is False

    career_stub = test_client.post("/api/career/roadmap")
    assert career_stub.status_code == 501

    interview_status = test_client.get("/api/interview/status")
    assert interview_status.status_code == 200
    assert interview_status.json()["module"] == "interview_simulator"
    assert interview_status.json()["implemented"] is False

    interview_start = test_client.post("/api/interview/start")
    assert interview_start.status_code == 501

    interview_answer = test_client.post("/api/interview/answer")
    assert interview_answer.status_code == 501
