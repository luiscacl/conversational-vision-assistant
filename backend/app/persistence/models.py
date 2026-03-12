from __future__ import annotations

import json
from datetime import datetime, timezone
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base for all ORM models."""


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class DBSession(Base):
    """Persisted session."""

    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    turn_counter: Mapped[int] = mapped_column(Integer, default=0)

    messages: Mapped[list["DBMessage"]] = relationship(
        "DBMessage",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="DBMessage.created_at",
    )
    turns: Mapped[list["DBTurn"]] = relationship(
        "DBTurn",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="DBTurn.started_at",
    )
    pipeline_events: Mapped[list["DBPipelineEvent"]] = relationship(
        "DBPipelineEvent",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="DBPipelineEvent.created_at",
    )
    pipeline_errors: Mapped[list["DBPipelineError"]] = relationship(
        "DBPipelineError",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="DBPipelineError.created_at",
    )


class DBMessage(Base):
    """Persisted chat message (user or assistant)."""

    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    message_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("sessions.session_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    turn_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    session: Mapped["DBSession"] = relationship("DBSession", back_populates="messages")


class DBTurn(Base):
    """Persisted turn (completed turn metadata)."""

    __tablename__ = "turns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    turn_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("sessions.session_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    transcription_duration_ms: Mapped[float | None] = mapped_column(nullable=True)
    vision_duration_ms: Mapped[float | None] = mapped_column(nullable=True)
    total_duration_ms: Mapped[float | None] = mapped_column(nullable=True)

    session: Mapped["DBSession"] = relationship("DBSession", back_populates="turns")
    visual_context: Mapped["DBVisualContext | None"] = relationship(
        "DBVisualContext",
        back_populates="turn",
        uselist=False,
        cascade="all, delete-orphan",
    )


class DBVisualContext(Base):
    """Persisted enriched visual context for a turn (Tier 2 memory)."""

    __tablename__ = "visual_context"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    turn_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("turns.turn_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    labels_json: Mapped[str] = mapped_column(Text, default="[]")
    ocr_text: Mapped[str] = mapped_column(Text, default="")
    objects_json: Mapped[str] = mapped_column(Text, default="[]")
    summary: Mapped[str] = mapped_column(Text, default="")
    keywords_json: Mapped[str] = mapped_column(Text, default="[]")
    confidence: Mapped[str] = mapped_column(String(16), default="empty")
    duration_ms: Mapped[float] = mapped_column(default=0.0)

    turn: Mapped["DBTurn"] = relationship("DBTurn", back_populates="visual_context")


class DBPipelineEvent(Base):
    """Persisted pipeline event for observability."""

    __tablename__ = "pipeline_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("sessions.session_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    turn_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    step: Mapped[str] = mapped_column(String(64), nullable=False)
    event: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    session: Mapped["DBSession"] = relationship("DBSession", back_populates="pipeline_events")


class DBPipelineError(Base):
    """Persisted pipeline error."""

    __tablename__ = "pipeline_errors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("sessions.session_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    turn_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    step: Mapped[str] = mapped_column(String(64), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    retryable: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    session: Mapped["DBSession"] = relationship("DBSession", back_populates="pipeline_errors")


