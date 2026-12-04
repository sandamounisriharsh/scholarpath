from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    # Provider selection: "auto" (uses Gemini if GEMINI_API_KEY set, else OmniRoute if OMNIROUTE_API_KEY set),
    # "gemini", or "omniroute"
    llm_provider: str = "auto"

    # Google Gemini API settings
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_embedding_model: str = "gemini-embedding-2"
    embedding_dim: int = 768

    # OmniRoute OpenAI-compatible gateway settings
    omniroute_api_key: str = ""
    omniroute_base_url: str = "http://localhost:20128/v1"
    omniroute_model: str = "auto/best-fast"
    omniroute_embedding_model: str = "gemini/gemini-embedding-2"

    database_path: str = "./data/skillbridge.db"
    storage_dir: str = "./data/storage"
    faiss_index_dir: str = "./data/faiss"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    default_student_id: str = "default-student"
    default_student_name: str = "Alex Student"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def active_provider(self) -> str:
        choice = self.llm_provider.strip().lower()
        if choice in {"gemini", "omniroute"}:
            return choice
        if self.omniroute_api_key.strip() and not self.gemini_api_key.strip():
            return "omniroute"
        return "gemini"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def ensure_directories(self) -> None:
        Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        Path(self.storage_dir).mkdir(parents=True, exist_ok=True)
        Path(self.faiss_index_dir).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
