from __future__ import annotations

import json
import math

import httpx

from app.config import Settings
from app.db.models import ResumeLLMReport
from app.services.gemini_client import DemoLLMClient, OmniRouteClientWrapper, create_llm_client


def test_create_llm_client_demo_mode():
    settings = Settings(llm_provider="demo", gemini_api_key="", omniroute_api_key="")
    client = create_llm_client(settings)
    assert isinstance(client, DemoLLMClient)
    assert client.is_configured is True

    vec = client.embed_text("Python FastAPI")
    assert len(vec) == settings.embedding_dim
    ans, tid = client.generate_text(
        "[Source 1: notes.md, Intro, chunk 0]\nPython FastAPI powers the backend.\n\nSTUDENT QUESTION:\nWhat powers the backend?"
    )
    assert "notes.md" in ans
    assert tid is not None

    rep = client.generate_structured(
        "JOB DESCRIPTION:\nRequires Python and Kubernetes.\nCANDIDATE RESUME (r.txt):\nBuilt Python services.",
        response_model=ResumeLLMReport,
    )
    assert any(s.skill == "Python" for s in rep.matched_skills)
    assert any(s.skill == "Kubernetes" for s in rep.missing_skills)


def test_create_llm_client_auto_selects_omniroute():
    settings = Settings(
        llm_provider="auto",
        gemini_api_key="",
        omniroute_api_key="omni-test-key",
        omniroute_base_url="http://localhost:20128/v1",
        omniroute_model="if/kimi-k2-thinking",
        omniroute_embedding_model="text-embedding-3-small",
    )
    client = create_llm_client(settings)
    assert isinstance(client, OmniRouteClientWrapper)
    assert client.provider_name == "omniroute"
    assert client.is_configured is True


def test_omniroute_chat_multiturn_structured_and_embeddings():
    seen_requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_requests.append((request.url.path, body))
        assert request.headers["Authorization"] == "Bearer omni-test-key"

        if request.url.path.endswith("/chat/completions"):
            if "response_format" in body:
                payload = {
                    "job_fit_score": 84,
                    "score_breakdown": {
                        "skills_match": 85,
                        "experience_relevance": 82,
                        "ats_readiness": 84,
                    },
                    "matched_skills": [
                        {"skill": "Python", "importance": "high", "evidence_or_note": "Built FastAPI APIs."}
                    ],
                    "missing_skills": [
                        {"skill": "Docker", "importance": "medium", "evidence_or_note": "Mentioned in JD."}
                    ],
                    "keyword_recommendations": ["Docker"],
                    "ats_warnings": [],
                    "bullet_rewrites": [],
                    "summary": "Strong Python fit.",
                }
                return httpx.Response(
                    200,
                    json={"choices": [{"message": {"content": f"```json\n{json.dumps(payload)}\n```"}}]},
                )
            turn_num = sum(1 for p, _ in seen_requests if p.endswith("/chat/completions"))
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": f"Answer turn {turn_num}"}}]},
            )

        if request.url.path.endswith("/embeddings"):
            inputs = body["input"]
            if isinstance(inputs, str):
                inputs = [inputs]
            data = [
                {"index": i, "embedding": [3.0, 4.0, 0.0]}
                for i, _ in enumerate(inputs)
            ]
            return httpx.Response(200, json={"data": data})

        return httpx.Response(404, json={"error": "not found"})

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = OmniRouteClientWrapper(
        api_key="omni-test-key",
        base_url="http://localhost:20128/v1",
        model="gemini-3.8-flash",
        embedding_model="text-embedding-3-small",
        http_client=http_client,
    )

    # Multi-turn chat
    ans1, id1 = client.generate_text("What is paging?", system_instruction="Be concise.")
    assert ans1 == "Answer turn 1"
    assert id1 is not None
    ans2, _ = client.generate_text("Give an example", previous_interaction_id=id1)
    assert ans2 == "Answer turn 2"
    second_messages = seen_requests[1][1]["messages"]
    assert any(m["role"] == "assistant" and m["content"] == "Answer turn 1" for m in second_messages)

    # Structured output (handles markdown fences)
    report = client.generate_structured("Analyze resume", response_model=ResumeLLMReport)
    assert report.job_fit_score == 84
    assert report.matched_skills[0].skill == "Python"

    # Embeddings normalized to unit length
    vecs = client.embed_texts(["chunk 1", "chunk 2"], title="notes.md")
    assert len(vecs) == 2
    norm = math.sqrt(sum(v * v for v in vecs[0]))
    assert abs(norm - 1.0) < 1e-6
