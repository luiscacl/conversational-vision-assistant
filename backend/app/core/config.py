from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[3]
_env_paths = [
    ROOT_DIR / ".env",
    ROOT_DIR / "backend" / ".env",
    Path.cwd() / "backend" / ".env",
]
for _p in _env_paths:
    if _p.exists():
        load_dotenv(_p, override=True)


@dataclass(slots=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Conversational Vision Assistant")
    environment: str = os.getenv("ENVIRONMENT", "development")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    frontend_origin: str = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")

    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    transcription_model: str = os.getenv("TRANSCRIPTION_MODEL", "gpt-4o-mini-transcribe")
    vision_model: str = os.getenv("VISION_MODEL", "gpt-4o-mini")
    response_model: str = os.getenv("RESPONSE_MODEL", "gpt-4o-mini")
    response_timeout_seconds: float = float(os.getenv("RESPONSE_TIMEOUT_SECONDS", "15"))
    transcription_language: str | None = os.getenv("TRANSCRIPTION_LANGUAGE") or None
    vision_timeout_seconds: float = float(os.getenv("VISION_TIMEOUT_SECONDS", "30"))
    transcription_timeout_seconds: float = float(os.getenv("TRANSCRIPTION_TIMEOUT_SECONDS", "30"))
    transcription_stub: bool = os.getenv("TRANSCRIPTION_STUB", "").lower() == "true"
    vision_stub: bool = os.getenv("VISION_STUB", "").lower() == "true"
    response_stub: bool = os.getenv("RESPONSE_STUB", "").lower() == "true"
    openai_skip_health_verify: bool = os.getenv("OPENAI_SKIP_HEALTH_VERIFY", "").lower() == "true"

    frame_stale_seconds: float = float(os.getenv("FRAME_STALE_SECONDS", "5"))
    snapshot_interval_ms: int = int(os.getenv("SNAPSHOT_INTERVAL_MS", "1000"))
    max_history_messages: int = int(os.getenv("MAX_HISTORY_MESSAGES", "6"))

    speech_inactivity_timeout_s: float = float(os.getenv("SPEECH_INACTIVITY_TIMEOUT_S", "1.1"))
    min_speech_duration_s: float = float(os.getenv("MIN_SPEECH_DURATION_S", "0.3"))
    max_turn_duration_s: float = float(os.getenv("MAX_TURN_DURATION_S", "30.0"))
    cors_origins: list[str] = field(default_factory=list)

    persistence_enabled: bool = os.getenv("PERSISTENCE_ENABLED", "").lower() == "true"
    database_url: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(ROOT_DIR / 'data' / 'assistant.db').resolve().as_posix()}",
    )
    vision_force_error: bool = os.getenv("VISION_FORCE_ERROR", "").lower() == "true"

    def __post_init__(self) -> None:
        raw_origins = os.getenv("CORS_ORIGINS", self.frontend_origin)
        self.cors_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

    @property
    def openai_configured(self) -> bool:
        return bool(self.openai_api_key)


settings = Settings()
