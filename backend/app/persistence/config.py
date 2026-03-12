from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from ..core.config import settings


def _migrate_visual_context(engine: object) -> None:
    """Add Phase 3 columns to visual_context if missing."""
    url = getattr(engine, "url", None) or ""
    if "sqlite" not in str(url):
        return
    with engine.connect() as conn:
        result = conn.execute(text("PRAGMA table_info(visual_context)"))
        cols = {row[1] for row in result}
        defaults = {"summary": "''", "keywords_json": "'[]'", "confidence": "'empty'"}
        for col in ("summary", "keywords_json", "confidence"):
            if col not in cols:
                conn.execute(text(
                    f"ALTER TABLE visual_context ADD COLUMN {col} TEXT DEFAULT {defaults[col]}"
                ))
                conn.commit()

_engine = None
_SessionFactory: sessionmaker[Session] | None = None


def _ensure_data_dir() -> None:
    """Create data directory for SQLite if it doesn't exist."""
    url = settings.database_url
    if url.startswith("sqlite"):
        path_str = url.replace("sqlite:///", "").split("?")[0]
        path = Path(path_str)
        path.parent.mkdir(parents=True, exist_ok=True)


def init_db() -> None:
    """Initialize database engine, create tables, and session factory."""
    global _engine, _SessionFactory

    _ensure_data_dir()
    _engine = create_engine(
        settings.database_url,
        connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {},
        echo=False,
    )

    from .models import Base
    Base.metadata.create_all(_engine)
    _migrate_visual_context(_engine)

    _SessionFactory = sessionmaker(
        bind=_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )


def get_session_factory() -> sessionmaker[Session]:
    """Return the session factory. Call init_db() first."""
    if _SessionFactory is None:
        init_db()
    assert _SessionFactory is not None
    return _SessionFactory
