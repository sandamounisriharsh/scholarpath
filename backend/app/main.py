from __future__ import annotations

from contextlib import asynccontextmanager
import inspect

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.dependencies import build_container
from app.routers import academic, auth, career, interview, profile, resume


def create_app(
    settings: Settings | None = None,
    gemini_override: object | None = None,
) -> FastAPI:
    active_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.container = build_container(
            settings=active_settings,
            gemini_override=gemini_override,
        )
        yield

    fastapi_kwargs = {
        "title": "SkillBridge AI API",
        "description": "SkillBridge AI: Academic RAG Assistant + Resume & Job-Fit Analyzer with Shared Student Skill Profile",
        "version": "0.1.0",
        "lifespan": lifespan,
    }
    # Disable FastAPI native OpenTelemetry when supported to prevent crashes if an
    # older global opentelemetry-api package is present on a contributor's machine.
    if "telemetry" in inspect.signature(FastAPI.__init__).parameters:
        fastapi_kwargs["telemetry"] = {
            "tracing": False,
            "metrics": False,
            "logs": False,
            "operation_spans": False,
        }

    app = FastAPI(**fastapi_kwargs)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["Health"])
    def health_check() -> dict:
        container = app.state.container
        container.sync_env_if_changed()
        index_stats = container.academic_agent.get_index_stats(
            student_id=active_settings.default_student_id
        )
        client = container.gemini
        provider = getattr(client, "provider_name", active_settings.active_provider)
        configured = bool(getattr(client, "is_configured", False))
        model = getattr(client, "model", active_settings.gemini_model)
        embedding_model = getattr(client, "embedding_model", active_settings.gemini_embedding_model)
        return {
            "status": "ok",
            "provider": provider,
            "api_configured": configured,
            "gemini_configured": configured,
            "model": model,
            "embedding_model": embedding_model,
            "faiss_index": index_stats,
        }

    app.include_router(auth.router)
    app.include_router(academic.router)
    app.include_router(resume.router)
    app.include_router(career.router)
    app.include_router(interview.router)
    app.include_router(profile.router)
    return app


app = create_app()
