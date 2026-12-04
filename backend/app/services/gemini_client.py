from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import re
from typing import Dict, List, Optional, Tuple, Type, TypeVar
import uuid

from google import genai
from google.genai import types
import httpx
from pydantic import BaseModel

from app.config import Settings

T = TypeVar("T", bound=BaseModel)


def _l2_normalize(vec: List[float]) -> List[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 0.0:
        return vec
    return [v / norm for v in vec]


def _fit_embedding_dim(vec: List[float], target_dim: int) -> List[float]:
    if target_dim > 0 and len(vec) > target_dim:
        vec = vec[:target_dim]
    return _l2_normalize(vec)


def _strip_json_fences(raw: str) -> str:
    cleaned = raw.strip()
    match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return cleaned


def format_embedding_input(text: str, title: Optional[str] = None, task_type: str = "document") -> str:
    """Format text according to gemini-embedding-2 task prefix guidance."""
    cleaned = text.strip()
    if task_type == "query":
        return f"task: question answering | query: {cleaned}"
    if task_type == "similarity":
        return f"task: sentence similarity | query: {cleaned}"
    doc_title = title.strip() if title and title.strip() else "none"
    return f"title: {doc_title} | text: {cleaned}"


class GeminiClientWrapper:
    """Wrapper around the official google-genai SDK (Interactions + Embeddings)."""

    provider_name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-3.8-flash",
        embedding_model: str = "gemini-embedding-2",
        embedding_dim: int = 768,
    ) -> None:
        self.api_key = api_key.strip()
        self.model = model
        self.embedding_model = embedding_model
        self.embedding_dim = embedding_dim
        self._client: Optional[genai.Client] = None
        if self.api_key:
            self._client = genai.Client(api_key=self.api_key)

    @property
    def is_configured(self) -> bool:
        return self._client is not None

    def _require_client(self) -> genai.Client:
        if self._client is None:
            raise RuntimeError(
                "No LLM API key is configured. Set GEMINI_API_KEY or OMNIROUTE_API_KEY in backend/.env and restart the backend."
            )
        return self._client

    def generate_text(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        previous_interaction_id: Optional[str] = None,
        temperature: float = 0.2,
    ) -> Tuple[str, Optional[str]]:
        """Create a model interaction and return (output_text, interaction_id)."""
        client = self._require_client()
        kwargs = {
            "model": self.model,
            "input": prompt,
            "generation_config": {"temperature": temperature},
        }
        if system_instruction:
            kwargs["system_instruction"] = system_instruction
        if previous_interaction_id:
            kwargs["previous_interaction_id"] = previous_interaction_id

        try:
            interaction = client.interactions.create(**kwargs)
        except Exception as exc:
            # Retry once without previous_interaction_id if a prior interaction ID became invalid/expired.
            if previous_interaction_id and "invalid_request" in str(exc).lower():
                kwargs.pop("previous_interaction_id", None)
                try:
                    interaction = client.interactions.create(**kwargs)
                except Exception as retry_exc:
                    raise RuntimeError(f"Gemini API error: {retry_exc}") from retry_exc
            else:
                raise RuntimeError(f"Gemini API error: {exc}") from exc

        return (interaction.output_text or "").strip(), getattr(interaction, "id", None)

    def generate_structured(
        self,
        prompt: str,
        response_model: Type[T],
        system_instruction: Optional[str] = None,
        temperature: float = 0.1,
    ) -> T:
        """Create a model interaction enforcing a Pydantic JSON schema via response_format."""
        client = self._require_client()
        kwargs = {
            "model": self.model,
            "input": prompt,
            "generation_config": {"temperature": temperature},
            "response_format": {
                "type": "text",
                "mime_type": "application/json",
                "schema": response_model.model_json_schema(),
            },
        }
        if system_instruction:
            kwargs["system_instruction"] = system_instruction

        try:
            interaction = client.interactions.create(**kwargs)
        except Exception as exc:
            raise RuntimeError(f"Gemini API error: {exc}") from exc

        raw_json = _strip_json_fences(interaction.output_text or "")
        return response_model.model_validate_json(raw_json)

    def embed_text(
        self,
        text: str,
        title: Optional[str] = None,
        task_type: str = "document",
    ) -> List[float]:
        """Embed a single text string with gemini-embedding-2 and normalize to unit L2 norm."""
        client = self._require_client()
        formatted = format_embedding_input(text=text, title=title, task_type=task_type)
        try:
            response = client.models.embed_content(
                model=self.embedding_model,
                contents=formatted,
                config=types.EmbedContentConfig(output_dimensionality=self.embedding_dim),
            )
        except Exception as exc:
            raise RuntimeError(f"Gemini embedding error: {exc}") from exc

        values = list(response.embeddings[0].values)
        return _fit_embedding_dim(values, self.embedding_dim)

    def embed_texts(
        self,
        texts: List[str],
        title: Optional[str] = None,
        task_type: str = "document",
    ) -> List[List[float]]:
        """Embed each text individually (gemini-embedding-2 aggregates lists if passed together)."""
        if not texts:
            return []
        if len(texts) == 1:
            return [self.embed_text(texts[0], title=title, task_type=task_type)]

        max_workers = min(4, len(texts))
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = [pool.submit(self.embed_text, t, title, task_type) for t in texts]
            return [f.result() for f in futures]


class OmniRouteClientWrapper:
    """OpenAI-compatible client wrapper for an OmniRoute AI gateway."""

    provider_name = "omniroute"

    def __init__(
        self,
        api_key: str,
        base_url: str = "http://localhost:20128/v1",
        model: str = "auto/best-fast",
        embedding_model: str = "gemini/gemini-embedding-2",
        embedding_dim: int = 768,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.embedding_model = embedding_model
        self.embedding_dim = embedding_dim
        self._http = http_client or httpx.Client(timeout=90.0)
        self._conversations: Dict[str, List[Dict[str, str]]] = {}

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def _headers(self) -> Dict[str, str]:
        if not self.api_key:
            raise RuntimeError(
                "OMNIROUTE_API_KEY is not configured. Set it in backend/.env and restart the backend."
            )
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _post(self, endpoint: str, payload: dict) -> dict:
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        try:
            res = self._http.post(url, headers=self._headers(), json=payload)
        except httpx.HTTPError as exc:
            raise RuntimeError(
                f"Failed to connect to OmniRoute at {self.base_url}: {exc}"
            ) from exc

        if res.status_code >= 400:
            raise RuntimeError(
                f"OmniRoute error ({res.status_code}) on {endpoint}: {res.text[:400]}"
            )
        return res.json()

    def generate_text(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        previous_interaction_id: Optional[str] = None,
        temperature: float = 0.2,
    ) -> Tuple[str, Optional[str]]:
        history = list(self._conversations.get(previous_interaction_id or "", []))
        messages: List[Dict[str, str]] = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.extend(history)
        messages.append({"role": "user", "content": prompt})

        data = self._post(
            "chat/completions",
            {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
            },
        )
        content = (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
            .strip()
        )
        new_id = f"omni-{uuid.uuid4().hex[:12]}"
        self._conversations[new_id] = history + [
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": content},
        ]
        return content, new_id

    def generate_structured(
        self,
        prompt: str,
        response_model: Type[T],
        system_instruction: Optional[str] = None,
        temperature: float = 0.1,
    ) -> T:
        schema = response_model.model_json_schema()
        sys_msg = (
            (system_instruction + "\n\n" if system_instruction else "")
            + "Return ONLY a valid JSON object matching this JSON schema:\n"
            + json.dumps(schema)
        )
        messages = [
            {"role": "system", "content": sys_msg},
            {"role": "user", "content": prompt},
        ]

        try:
            data = self._post(
                "chat/completions",
                {
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {
                            "name": response_model.__name__,
                            "schema": schema,
                        },
                    },
                },
            )
        except RuntimeError:
            data = self._post(
                "chat/completions",
                {
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    "response_format": {"type": "json_object"},
                },
            )

        raw = (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
        )
        return response_model.model_validate_json(_strip_json_fences(raw))

    def _embed_payload(self, input_value) -> dict:
        payload = {
            "model": self.embedding_model,
            "input": input_value,
            "dimensions": self.embedding_dim,
        }
        try:
            return self._post("embeddings", payload)
        except RuntimeError:
            # Retry without dimensions in case an upstream model ignores/rejects it.
            payload.pop("dimensions", None)
            return self._post("embeddings", payload)

    def embed_text(
        self,
        text: str,
        title: Optional[str] = None,
        task_type: str = "document",
    ) -> List[float]:
        input_text = f"{title}: {text}" if title and task_type == "document" else text
        data = self._embed_payload(input_text)
        embedding = list(data["data"][0]["embedding"])
        return _fit_embedding_dim(embedding, self.embedding_dim)

    def embed_texts(
        self,
        texts: List[str],
        title: Optional[str] = None,
        task_type: str = "document",
    ) -> List[List[float]]:
        if not texts:
            return []
        inputs = [
            (f"{title}: {t}" if title and task_type == "document" else t)
            for t in texts
        ]
        data = self._embed_payload(inputs)
        items = sorted(data.get("data", []), key=lambda item: item.get("index", 0))
        if len(items) == len(texts):
            return [_fit_embedding_dim(list(item["embedding"]), self.embedding_dim) for item in items]
        return [self.embed_text(t, title=title, task_type=task_type) for t in texts]


class DemoLLMClient:
    """Offline demo provider (LLM_PROVIDER=demo) for testing without OmniRoute or API keys."""

    provider_name = "demo"
    model = "offline-demo"
    embedding_model = "local-hash-768"

    def __init__(self, embedding_dim: int = 768) -> None:
        self.embedding_dim = embedding_dim

    @property
    def is_configured(self) -> bool:
        return True

    def generate_text(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        previous_interaction_id: Optional[str] = None,
        temperature: float = 0.2,
    ) -> Tuple[str, Optional[str]]:
        context_section = prompt.split("STUDENT QUESTION:")[0]
        sources = re.findall(r"\[Source \d+:\s*([^,\]]+),\s*([^,\]]+),\s*chunk \d+\]\s*\n([^\n]+)", context_section)
        if not sources:
            return (
                "### Direct Answer\nRunning in offline demo mode (`LLM_PROVIDER=demo`). No matching study passages were found.\n",
                f"demo-{uuid.uuid4().hex[:10]}",
            )
        top_file, top_loc, top_line = sources[0]
        bullets = "\n".join(
            f"- **{fname.strip()} ({loc.strip()}):** {snippet.strip()[:180]} [{fname.strip()}, {loc.strip()}]"
            for fname, loc, snippet in sources[:3]
        )
        answer = (
            f"### Direct Answer\n"
            f"Based on your uploaded materials (offline demo mode), the closest relevant passage is in **{top_file.strip()}** [{top_file.strip()}, {top_loc.strip()}].\n\n"
            f"### Key Details\n{bullets}"
        )
        return answer, f"demo-{uuid.uuid4().hex[:10]}"

    def generate_structured(
        self,
        prompt: str,
        response_model: Type[T],
        system_instruction: Optional[str] = None,
        temperature: float = 0.1,
    ) -> T:
        from app.db.models import BulletRewrite, ResumeLLMReport, ScoreBreakdown, SkillItem

        if response_model is not ResumeLLMReport:
            raise RuntimeError(f"Offline demo mode does not support schema {response_model.__name__}.")

        jd_part = ""
        resume_part = ""
        if "JOB DESCRIPTION:" in prompt and "CANDIDATE RESUME" in prompt:
            jd_part = prompt.split("JOB DESCRIPTION:", 1)[1].split("CANDIDATE RESUME", 1)[0]
            resume_part = prompt.split("CANDIDATE RESUME", 1)[1]

        common_skills = [
            "Python", "FastAPI", "SQL", "PostgreSQL", "SQLite", "React", "JavaScript",
            "TypeScript", "Docker", "Kubernetes", "Git", "AWS", "GCP", "Java", "C++",
            "Machine Learning", "PyTorch", "REST API", "HTML", "CSS",
        ]
        jd_lower = jd_part.lower()
        res_lower = resume_part.lower()

        matched: List[SkillItem] = []
        missing: List[SkillItem] = []
        for skill in common_skills:
            if skill.lower() in jd_lower:
                if skill.lower() in res_lower:
                    matched.append(
                        SkillItem(skill=skill, importance="high", evidence_or_note="Mentioned in resume text.")
                    )
                else:
                    missing.append(
                        SkillItem(skill=skill, importance="high", evidence_or_note="Listed in JD but not found in resume.")
                    )

        total = len(matched) + len(missing)
        fit = int(round((len(matched) / total) * 100)) if total else 72
        fit = max(35, min(95, fit))

        sample_line = next(
            (ln.strip() for ln in resume_part.splitlines() if len(ln.strip()) > 30 and ":" not in ln[:15]),
            "Worked on technical projects listed in resume.",
        )
        report = ResumeLLMReport(
            job_fit_score=fit,
            score_breakdown=ScoreBreakdown(
                skills_match=fit,
                experience_relevance=min(95, fit + 4),
                ats_readiness=78,
            ),
            matched_skills=matched[:8],
            missing_skills=missing[:8],
            keyword_recommendations=[m.skill for m in missing[:5]],
            ats_warnings=["Running in offline demo mode (LLM_PROVIDER=demo); set GEMINI_API_KEY for full AI evaluation."],
            bullet_rewrites=[
                BulletRewrite(
                    original_bullet=sample_line[:160],
                    suggested_rewrite=sample_line[:160],
                    reason="Preserved original statement in offline demo mode without inventing metrics.",
                )
            ],
            summary=f"Offline demo review found {len(matched)} matched and {len(missing)} missing skills from the job description. Configure GEMINI_API_KEY in backend/.env for full AI feedback.",
        )
        return report  # type: ignore[return-value]

    def embed_text(
        self,
        text: str,
        title: Optional[str] = None,
        task_type: str = "document",
    ) -> List[float]:
        vec = [0.0] * self.embedding_dim
        tokens = re.findall(r"[a-z0-9]+", f"{title or ''} {text}".lower())
        if not tokens:
            vec[0] = 1.0
            return vec
        for tok in tokens:
            digest = hashlib.sha256(tok.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self.embedding_dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[idx] += sign
        return _l2_normalize(vec)

    def embed_texts(
        self,
        texts: List[str],
        title: Optional[str] = None,
        task_type: str = "document",
    ) -> List[List[float]]:
        return [self.embed_text(t, title=title, task_type=task_type) for t in texts]


def create_llm_client(settings: Settings):
    """Instantiate the configured LLM & embedding client (Gemini, OmniRoute, or offline Demo)."""
    if settings.active_provider == "demo":
        return DemoLLMClient(embedding_dim=settings.embedding_dim)
    if settings.active_provider == "omniroute":
        return OmniRouteClientWrapper(
            api_key=settings.omniroute_api_key,
            base_url=settings.omniroute_base_url,
            model=settings.omniroute_model,
            embedding_model=settings.omniroute_embedding_model,
            embedding_dim=settings.embedding_dim,
        )
    return GeminiClientWrapper(
        api_key=settings.gemini_api_key,
        model=settings.gemini_model,
        embedding_model=settings.gemini_embedding_model,
        embedding_dim=settings.embedding_dim,
    )
