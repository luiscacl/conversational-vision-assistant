from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from ..models import ChatMessage, SessionState, TurnStatus, VisionResult
from ..models import VisualContext
from .constants import CONFIDENCE_EMPTY, CONFIDENCE_VALUES, ROLE_USER, ROLE_ASSISTANT
from .models import (
    DBPipelineError,
    DBPipelineEvent,
    DBSession,
    DBMessage,
    DBTurn,
    DBVisualContext,
)


class ConversationRepository:
    """Repository for session, turn, message, and visual persistence."""

    def __init__(self, session_factory: type[Session]) -> None:
        self._session_factory = session_factory

    def save_session(self, session_state: SessionState) -> None:
        """Persist or update a session and its messages."""
        with self._session_factory() as db:
            existing = db.query(DBSession).filter(
                DBSession.session_id == session_state.session_id,
            ).first()

            if existing:
                existing.turn_counter = session_state.turn_counter
                for msg in session_state.messages:
                    if not self._message_exists(db, msg.id):
                        self._insert_message(db, existing.session_id, msg)
            else:
                db_session = DBSession(
                    session_id=session_state.session_id,
                    created_at=self._parse_iso(session_state.created_at),
                    turn_counter=session_state.turn_counter,
                )
                db.add(db_session)
                for msg in session_state.messages:
                    self._insert_message(db, session_state.session_id, msg)

            db.commit()

    def _message_exists(self, db: Session, message_id: str) -> bool:
        return db.query(DBMessage).filter(DBMessage.message_id == message_id).first() is not None

    def _insert_message(
        self,
        db: Session,
        session_id: str,
        msg: ChatMessage,
        turn_id: str | None = None,
    ) -> None:
        from ..models import METADATA_TURN_ID

        meta = msg.metadata or {}
        turn_id = turn_id or (meta.get(METADATA_TURN_ID) if isinstance(meta.get(METADATA_TURN_ID), str) else None)
        role = msg.role if msg.role in (ROLE_USER, ROLE_ASSISTANT) else ROLE_USER
        db_msg = DBMessage(
            message_id=msg.id,
            session_id=session_id,
            turn_id=turn_id,
            role=role,
            text=msg.text,
            metadata_json=json.dumps(meta),
            created_at=self._parse_iso(msg.created_at),
        )
        db.add(db_msg)

    def create_turn_record(
        self,
        session_id: str,
        turn_id: str,
        status: str | TurnStatus = TurnStatus.COLLECTING,
    ) -> None:
        """Create a turn record at turn start (real-time persistence)."""
        status_str = str(status)
        with self._session_factory() as db:
            if db.query(DBTurn).filter(DBTurn.turn_id == turn_id).first():
                return
            db.add(DBTurn(
                turn_id=turn_id,
                session_id=session_id,
                status=status_str,
            ))
            db.commit()

    def save_message(
        self,
        session_id: str,
        message: ChatMessage,
        turn_id: str | None = None,
    ) -> None:
        """Persist a single message (user or assistant)."""
        with self._session_factory() as db:
            if self._message_exists(db, message.id):
                return
            self._insert_message(db, session_id, message, turn_id)
            db.commit()

    def save_visual_context(
        self,
        turn_id: str,
        visual: VisualContext | VisionResult,
    ) -> None:
        """Persist enriched visual context for a turn."""
        with self._session_factory() as db:
            if db.query(DBVisualContext).filter(DBVisualContext.turn_id == turn_id).first():
                return
            if isinstance(visual, VisualContext):
                conf = visual.confidence or CONFIDENCE_EMPTY
                if conf not in CONFIDENCE_VALUES:
                    conf = CONFIDENCE_EMPTY
                db.add(DBVisualContext(
                    turn_id=turn_id,
                    labels_json=json.dumps(visual.labels),
                    ocr_text=visual.ocr_text or "",
                    objects_json=json.dumps(visual.objects),
                    summary=visual.summary or "",
                    keywords_json=json.dumps(visual.keywords),
                    confidence=conf,
                    duration_ms=visual.duration_ms,
                ))
            else:
                db.add(DBVisualContext(
                    turn_id=turn_id,
                    labels_json=json.dumps(visual.labels),
                    ocr_text=visual.ocr_text or "",
                    objects_json=json.dumps(visual.objects),
                    summary="",
                    keywords_json="[]",
                    confidence=CONFIDENCE_EMPTY,
                    duration_ms=visual.duration_ms,
                ))
            db.commit()

    def update_turn_completed(
        self,
        session_id: str,
        turn_id: str,
        transcript: str | None,
        response_text: str | None,
        transcription_duration_ms: float | None,
        vision_duration_ms: float | None,
        total_duration_ms: float | None,
    ) -> None:
        """Update turn with completed status and final data."""
        with self._session_factory() as db:
            db_turn = db.query(DBTurn).filter(DBTurn.turn_id == turn_id).first()
            if db_turn:
                db_turn.status = str(TurnStatus.COMPLETED)
                db_turn.transcript = transcript
                db_turn.response_text = response_text
                db_turn.transcription_duration_ms = transcription_duration_ms
                db_turn.vision_duration_ms = vision_duration_ms
                db_turn.total_duration_ms = total_duration_ms
            else:
                db.add(DBTurn(
                    turn_id=turn_id,
                    session_id=session_id,
                    status=str(TurnStatus.COMPLETED),
                    transcript=transcript,
                    response_text=response_text,
                    transcription_duration_ms=transcription_duration_ms,
                    vision_duration_ms=vision_duration_ms,
                    total_duration_ms=total_duration_ms,
                ))
            db.commit()

    def update_turn_failed(self, session_id: str, turn_id: str) -> None:
        """Update turn with failed status."""
        with self._session_factory() as db:
            db_turn = db.query(DBTurn).filter(DBTurn.turn_id == turn_id).first()
            if db_turn:
                db_turn.status = str(TurnStatus.FAILED)
            else:
                db.add(DBTurn(
                    turn_id=turn_id,
                    session_id=session_id,
                    status=str(TurnStatus.FAILED),
                ))
            db.commit()

    def save_pipeline_error(
        self,
        session_id: str,
        step: str,
        code: str,
        message: str,
        retryable: bool = False,
        turn_id: str | None = None,
    ) -> None:
        """Persist a pipeline error."""
        with self._session_factory() as db:
            db.add(DBPipelineError(
                session_id=session_id,
                turn_id=turn_id,
                step=step,
                code=code,
                message=message,
                retryable=retryable,
            ))
            db.commit()

    def save_turn(
        self,
        session_id: str,
        turn_id: str,
        status: str,
        transcript: str | None,
        response_text: str | None,
        transcription_duration_ms: float | None,
        vision_duration_ms: float | None,
        total_duration_ms: float | None,
        visual: VisionResult | None = None,
    ) -> None:
        """Persist a completed turn and optional visual context (legacy/batch)."""
        self.update_turn_completed(
            session_id=session_id,
            turn_id=turn_id,
            transcript=transcript,
            response_text=response_text,
            transcription_duration_ms=transcription_duration_ms,
            vision_duration_ms=vision_duration_ms,
            total_duration_ms=total_duration_ms,
        )
        if visual:
            self.save_visual_context(turn_id, visual)

    def save_pipeline_event(
        self,
        session_id: str,
        step: str,
        event: str,
        status: str,
        turn_id: str | None = None,
    ) -> None:
        """Persist a pipeline event for observability."""
        with self._session_factory() as db:
            db.add(DBPipelineEvent(
                session_id=session_id,
                turn_id=turn_id,
                step=step,
                event=event,
                status=status,
            ))
            db.commit()

    def create_session_record(self, session_id: str, turn_counter: int = 0) -> None:
        """Create a minimal session record (for create_session)."""
        with self._session_factory() as db:
            if db.query(DBSession).filter(DBSession.session_id == session_id).first():
                return
            db.add(DBSession(
                session_id=session_id,
                turn_counter=turn_counter,
            ))
            db.commit()

    def _parse_iso(self, s: str) -> Any:
        """Parse ISO datetime string. Returns datetime or falls back to now."""
        from datetime import datetime
        try:
            return datetime.fromisoformat(s.replace("Z", "+00:00"))
        except (ValueError, TypeError):
            from .models import utc_now
            return utc_now()
