"""Application configuration loaded securely from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Centralized settings for backend, AI, RAG, and storage."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM provider configuration: "gemini" (default), "local" (offline heuristic, no key), or "ollama" (local LLM)
    llm_provider: str = Field(default="gemini", alias="LLM_PROVIDER")
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-2.5-flash", alias="GEMINI_MODEL")
    ollama_base_url: str = Field(default="http://127.0.0.1:11434", alias="OLLAMA_BASE_URL")
    ollama_model: str = Field(default="llama3.2", alias="OLLAMA_MODEL")

    # Qdrant vector store configuration
    qdrant_url: str = Field(default="local", alias="QDRANT_URL")
    qdrant_api_key: Optional[str] = Field(default=None, alias="QDRANT_API_KEY")
    qdrant_local_path: str = Field(default=str(BASE_DIR / "qdrant_data"), alias="QDRANT_LOCAL_PATH")

    # Relational database (SQLite default, PostgreSQL supported)
    database_url: str = Field(
        default=f"sqlite:///{(BASE_DIR / 'script_continuity.db').as_posix()}",
        alias="DATABASE_URL",
    )

    # Hugging Face embedding model
    embedding_model: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2",
        alias="EMBEDDING_MODEL",
    )

    # Server endpoints
    backend_host: str = Field(default="127.0.0.1", alias="BACKEND_HOST")
    backend_port: int = Field(default=8000, alias="BACKEND_PORT")
    frontend_port: int = Field(default=8501, alias="FRONTEND_PORT")
    backend_url: str = Field(default="http://127.0.0.1:8000", alias="BACKEND_URL")

    # Storage & security
    uploads_dir: Path = Field(default=BASE_DIR / "uploads")
    reports_dir: Path = Field(default=BASE_DIR / "reports")
    max_upload_size_mb: int = Field(default=25, alias="MAX_UPLOAD_SIZE_MB")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def has_gemini_key(self) -> bool:
        key = (self.gemini_api_key or "").strip()
        return bool(key) and not key.startswith("your_") and key != "CHANGE_ME"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings and ensure required directories exist."""
    settings = Settings()
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    settings.reports_dir.mkdir(parents=True, exist_ok=True)
    return settings
