from __future__ import annotations

from ..core.logging import pipeline_logger
from ..models import ChatMessage, TurnStatus, VisualContext, VisionResult
from ..protocol.events import PipelineStep

from .repositories import ConversationRepository


class PersistenceFacade:
    def __init__(self, repo: ConversationRepository) -> None:
        self._repo = repo

    def _safe(self, op: str, fn: object, *args: object, **kwargs: object) -> None:
        log = pipeline_logger(PipelineStep.CONNECTION)
        try:
            if callable(fn):
                fn(*args, **kwargs)
            log.debug("persistence.written", operation=op)
        except Exception as exc:
            log.warning(
                "persistence.failed",
                operation=op,
                error=str(exc),
                exc_info=True,
            )

    def on_session_start(self, session_id: str, turn_counter: int = 0) -> None:
        """Write: session created."""
        self._safe(
            "create_session_record",
            self._repo.create_session_record,
            session_id,
            turn_counter,
        )

    def on_turn_start(
        self,
        session_id: str,
        turn_id: str,
        status: str | TurnStatus = TurnStatus.COLLECTING,
    ) -> None:
        """Write: turn created."""
        self._safe(
            "create_turn_record",
            self._repo.create_turn_record,
            session_id,
            turn_id,
            status,
        )

    def on_user_message(self, session_id: str, turn_id: str, message: ChatMessage) -> None:
        """Write: user message (transcript)."""
        self._safe(
            "save_message",
            self._repo.save_message,
            session_id,
            message,
            turn_id,
        )

    def on_vision_completed(self, turn_id: str, visual: VisualContext | VisionResult) -> None:
        """Write: visual context."""
        self._safe(
            "save_visual_context",
            self._repo.save_visual_context,
            turn_id,
            visual,
        )

    def on_assistant_message(self, session_id: str, turn_id: str, message: ChatMessage) -> None:
        """Write: assistant message."""
        self._safe(
            "save_message",
            self._repo.save_message,
            session_id,
            message,
            turn_id,
        )

    def on_turn_completed(
        self,
        session_id: str,
        turn_id: str,
        transcript: str | None,
        response_text: str | None,
        transcription_duration_ms: float | None,
        vision_duration_ms: float | None,
        total_duration_ms: float | None,
    ) -> None:
        """Write: turn completed (update)."""
        self._safe(
            "update_turn_completed",
            self._repo.update_turn_completed,
            session_id,
            turn_id,
            transcript,
            response_text,
            transcription_duration_ms,
            vision_duration_ms,
            total_duration_ms,
        )

    def on_turn_failed(self, session_id: str, turn_id: str) -> None:
        """Write: turn failed (update)."""
        self._safe(
            "update_turn_failed",
            self._repo.update_turn_failed,
            session_id,
            turn_id,
        )

    def on_pipeline_error(
        self,
        session_id: str,
        step: str,
        code: str,
        message: str,
        retryable: bool = False,
        turn_id: str | None = None,
    ) -> None:
        """Write: pipeline error."""
        def _call() -> None:
            self._repo.save_pipeline_error(
                session_id=session_id,
                step=step,
                code=code,
                message=message,
                retryable=retryable,
                turn_id=turn_id,
            )
        self._safe("save_pipeline_error", _call)

    def on_pipeline_event(
        self,
        session_id: str,
        step: str,
        event: str,
        status: str,
        turn_id: str | None = None,
    ) -> None:
        """Write: pipeline event."""
        def _call() -> None:
            self._repo.save_pipeline_event(
                session_id=session_id,
                step=step,
                event=event,
                status=status,
                turn_id=turn_id,
            )
        self._safe("save_pipeline_event", _call)

    def save_session(self, session_state: object) -> None:
        """Write: full session (on session end)."""
        self._safe(
            "save_session",
            self._repo.save_session,
            session_state,
        )
