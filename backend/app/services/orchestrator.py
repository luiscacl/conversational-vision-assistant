"""
Central orchestrator for session and turn lifecycle.

Uses SessionStore for session persistence (Tier 1: in-memory).
Exposes clearly-named methods for each pipeline action and never imports
WebSocket or FastAPI. Outbound messages are sent via a ``Sender`` callback
passed in by the transport layer.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from time import perf_counter
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from ..core.config import settings
from ..core.errors import PipelineError
from ..core.logging import pipeline_logger
from ..core.timer import TurnTimer
from ..models import (
    ChatMessage,
    METADATA_TRANSCRIPTION_MS,
    METADATA_TURN_ID,
    METADATA_VISION_MS,
    SessionState,
    TurnState,
    TurnStatus,
)
from ..protocol.events import (
    ConversationPhase,
    ErrorCode,
    PipelineStep,
)
from ..protocol.payloads import (
    assistant_message_payload,
    speech_ended_payload,
    status_payload,
    user_message_payload,
)
from .response_composer import ResponseComposer
from .speech_detector import SpeechDetector
from .transcription import TranscriptionService
from .vision import VisionService
from .visual_context_builder import build_visual_context

if TYPE_CHECKING:
    from ..storage.session_store import SessionStore

Sender = Callable[[dict[str, Any]], Awaitable[None]]


class ConversationOrchestrator:
    def __init__(
        self,
        *,
        session_store: SessionStore,
        transcription: TranscriptionService,
        vision: VisionService,
        composer: ResponseComposer,
        persistence_repo: object | None = None,
    ) -> None:
        self._store = session_store
        self._detectors: dict[str, SpeechDetector] = {}
        self._transcription = transcription
        self._vision = vision
        self._composer = composer
        self._persistence_repo = persistence_repo

    def start_session(self) -> SessionState:
        session = self._store.create_session()
        self._detectors[session.session_id] = SpeechDetector(
            inactivity_timeout_s=settings.speech_inactivity_timeout_s,
            min_speech_duration_s=settings.min_speech_duration_s,
            max_turn_duration_s=settings.max_turn_duration_s,
        )
        log = pipeline_logger(PipelineStep.CONNECTION, session_id=session.session_id)
        log.info("session.created", status="started")
        return session

    def end_session(self, session_id: str) -> None:
        self._detectors.pop(session_id, None)
        self._store.delete_session(session_id)
        log = pipeline_logger(PipelineStep.CONNECTION, session_id=session_id)
        log.info("session.destroyed", status="completed")

    def session_count(self) -> int:
        return self._store.session_count()

    def get_current_turn_id(self, session_id: str) -> str | None:
        session = self._store.get_session(session_id)
        if session is None or session.current_turn is None:
            return None
        return session.current_turn.turn_id

    def record_pipeline_error(
        self,
        session_id: str,
        error: PipelineError,
        turn_id: str | None = None,
    ) -> None:
        tid = turn_id or self.get_current_turn_id(session_id)
        if self._persistence_repo is not None and hasattr(self._persistence_repo, "on_pipeline_error"):
            self._persistence_repo.on_pipeline_error(
                session_id=session_id,
                turn_id=tid,
                step=str(error.step),
                code=str(error.code),
                message=error.message,
                retryable=error.is_retryable,
            )

    def start_turn_if_needed(self, session_id: str) -> TurnState:
        session = self._store.get_session(session_id)
        if session is None:
            raise PipelineError(
                step=PipelineStep.CONNECTION,
                code=ErrorCode.TURN_IN_PROGRESS,
                message="Session not found.",
            )

        turn = session.current_turn

        if turn is not None and turn.status not in (TurnStatus.COMPLETED, TurnStatus.FAILED):
            return turn

        session.turn_counter += 1
        new_turn = TurnState(turn_id=str(uuid4()), session_id=session_id)
        session.current_turn = new_turn

        log = pipeline_logger(PipelineStep.CONVERSATION, session_id=session_id, turn_id=new_turn.turn_id)
        log.info("turn.created", status="started", turn_number=session.turn_counter)

        if self._persistence_repo is not None:
            if hasattr(self._persistence_repo, "on_turn_start"):
                self._persistence_repo.on_turn_start(session_id, new_turn.turn_id, "collecting")
            if hasattr(self._persistence_repo, "on_pipeline_event"):
                self._persistence_repo.on_pipeline_event(
                    session_id, "conversation", "turn.created", "started", new_turn.turn_id
                )
        return new_turn

    def ingest_audio_chunk(self, session_id: str, chunk: bytes, mime_type: str) -> int:
        turn = self.start_turn_if_needed(session_id)
        count = turn.append_chunk(chunk, mime_type)

        log = pipeline_logger(PipelineStep.AUDIO_CAPTURE, session_id=session_id, turn_id=turn.turn_id)
        log.debug("audio.chunk_received", status="received", bytes=len(chunk), chunk_index=count, mime_type=mime_type)
        return count

    async def check_speech_end(self, session_id: str, has_speech: bool, send: Sender) -> None:
        detector = self._detectors.get(session_id)
        if detector is None:
            return

        reason = detector.on_chunk(has_speech, perf_counter())
        if reason is None:
            return

        session = self._store.get_session(session_id)
        turn = session.current_turn if session else None
        turn_id = turn.turn_id if turn else None

        detector_metrics = detector.metrics()
        log = pipeline_logger(PipelineStep.SPEECH_DETECTION, session_id=session_id, turn_id=turn_id)
        log.info("speech.ended", status="completed", reason=reason, **detector_metrics)
        await send(speech_ended_payload(reason, detector_metrics))

    def attach_frame(self, session_id: str, frame: bytes, mime_type: str) -> None:
        session = self._store.get_session(session_id)
        if session is None:
            return
        session.set_latest_frame(frame, mime_type)

        turn = session.current_turn
        turn_id = turn.turn_id if turn else None

        log = pipeline_logger(PipelineStep.VIDEO_CAPTURE, session_id=session_id, turn_id=turn_id)
        log.debug("frame.received", status="received", bytes=len(frame), mime_type=mime_type)

    def mark_speech_ended(self, session_id: str) -> None:
        session = self._store.get_session(session_id)
        if session is None:
            return
        turn = session.current_turn

        if turn is None or turn.status != TurnStatus.COLLECTING:
            return

        turn.status = TurnStatus.SPEECH_ENDED
        turn.frame_data_url = session.latest_frame_data_url()
        turn.frame_bytes = session.latest_frame_bytes
        turn.frame_mime_type = session.latest_frame_mime_type

        log = pipeline_logger(PipelineStep.SPEECH_DETECTION, session_id=session_id, turn_id=turn.turn_id)
        log.info("speech.turn_ended", status="completed", has_frame=turn.frame_bytes is not None)

    async def finalize_turn_when_ready(self, session_id: str, send: Sender) -> None:
        session = self._store.get_session(session_id)
        if session is None:
            raise PipelineError(
                step=PipelineStep.CONNECTION,
                code=ErrorCode.TURN_IN_PROGRESS,
                message="Session not found.",
            )

        turn = session.current_turn

        if turn is None or turn.status != TurnStatus.SPEECH_ENDED:
            raise PipelineError(
                step=PipelineStep.CONVERSATION,
                code=ErrorCode.TURN_IN_PROGRESS,
                message="No turn is ready for finalization.",
            )

        async with session.processing_lock:
            timer = TurnTimer()
            log = pipeline_logger(PipelineStep.CONVERSATION, session_id=session_id, turn_id=turn.turn_id)

            timer.start("audio_preparation")
            audio_bytes, audio_mime_type, chunk_count = turn.consume_audio()
            if not audio_bytes or not audio_mime_type:
                self.fail_turn(session_id, PipelineError(
                    step=PipelineStep.AUDIO_CAPTURE,
                    code=ErrorCode.EMPTY_AUDIO_BUFFER,
                    message="No audio was available for the current turn.",
                ))
                raise PipelineError(
                    step=PipelineStep.AUDIO_CAPTURE,
                    code=ErrorCode.EMPTY_AUDIO_BUFFER,
                    message="No audio was available for the current turn.",
                )
            timer.stop("audio_preparation")

            turn.status = TurnStatus.TRANSCRIBING
            await send(status_payload(ConversationPhase.TRANSCRIBING))

            log.info("turn.started", status="started", audio_bytes=len(audio_bytes), chunk_count=chunk_count)

            if self._persistence_repo is not None and hasattr(self._persistence_repo, "on_pipeline_event"):
                self._persistence_repo.on_pipeline_event(
                    session_id, "conversation", "turn.started", "started", turn.turn_id
                )

            timer.start("transcription")
            try:
                transcription = await self._transcription.transcribe(
                    session_id=session_id,
                    turn_id=turn.turn_id,
                    audio_bytes=audio_bytes,
                    mime_type=audio_mime_type,
                )
            except PipelineError:
                self.fail_turn(session_id, None)
                raise
            timer.stop("transcription")

            transcript_text = str(transcription["text"])
            turn.transcript = transcript_text
            turn.transcription_duration_ms = round(float(transcription["duration_ms"]), 2)

            user_message = ChatMessage(
                role="user",
                text=transcript_text,
                metadata={
                    METADATA_TRANSCRIPTION_MS: turn.transcription_duration_ms,
                    METADATA_TURN_ID: turn.turn_id,
                },
            )
            session.add_message(user_message)
            await send(user_message_payload(user_message.to_payload()))

            if self._persistence_repo is not None:
                if hasattr(self._persistence_repo, "on_user_message"):
                    self._persistence_repo.on_user_message(session_id, turn.turn_id, user_message)
                if hasattr(self._persistence_repo, "on_pipeline_event"):
                    self._persistence_repo.on_pipeline_event(
                        session_id, "transcription", "transcription.completed", "succeeded", turn.turn_id
                    )

            timer.start("frame_retrieval")
            if turn.frame_bytes is None or turn.frame_mime_type is None:
                self.fail_turn(session_id, None)
                raise PipelineError(
                    step=PipelineStep.VIDEO_CAPTURE,
                    code=ErrorCode.FRAME_MISSING,
                    message="No video frame was available for this turn.",
                )
            timer.stop("frame_retrieval")

            turn.status = TurnStatus.ANALYZING
            await send(status_payload(ConversationPhase.ANALYZING))

            timer.start("vision")
            try:
                visual = await self._vision.analyze(
                    session_id=session_id,
                    turn_id=turn.turn_id,
                    frame_bytes=turn.frame_bytes,
                    mime_type=turn.frame_mime_type,
                )
            except PipelineError:
                self.fail_turn(session_id, None)
                raise
            timer.stop("vision")

            turn.vision_duration_ms = round(visual.duration_ms, 2)

            enriched = build_visual_context(visual)
            if self._persistence_repo is not None:
                if hasattr(self._persistence_repo, "on_vision_completed"):
                    self._persistence_repo.on_vision_completed(turn.turn_id, enriched)
                if hasattr(self._persistence_repo, "on_pipeline_event"):
                    self._persistence_repo.on_pipeline_event(
                        session_id, "vision", "vision.completed", "succeeded", turn.turn_id
                    )

            history_messages = session.messages[:-1]
            visual_history = list(session.visual_contexts)
            named_anchors = {
                alias: a.visual for alias, a in session.memory_anchors.items()
                if a.visual is not None
            } if session.memory_anchors else None

            timer.start("response_composition")
            response = await self._composer.compose(
                transcript=transcript_text,
                visual=visual,
                session_id=session_id,
                turn_id=turn.turn_id,
                history_messages=history_messages,
                visual_history=visual_history,
                named_anchors=named_anchors,
            )
            timer.stop("response_composition")
            memory_used = bool(response.get("memory_used", False))

            anchor_to_store = response.get("anchor_to_store")
            if anchor_to_store is not None:
                session.add_anchor(anchor_to_store)

            timer.start("response_delivery")

            response_text = str(response["text"])
            turn.response_text = response_text
            turn.total_duration_ms = timer.total_ms

            metrics_dict = timer.to_camel_case_dict()

            assistant_message = ChatMessage(
                role="assistant",
                text=response_text,
                metadata={
                    METADATA_VISION_MS: turn.vision_duration_ms,
                    METADATA_TURN_ID: turn.turn_id,
                },
            )
            session.add_message(assistant_message)

            if self._persistence_repo is not None:
                if hasattr(self._persistence_repo, "on_assistant_message"):
                    self._persistence_repo.on_assistant_message(session_id, turn.turn_id, assistant_message)
                if hasattr(self._persistence_repo, "on_pipeline_event"):
                    self._persistence_repo.on_pipeline_event(
                        session_id, "response_composition", "composition.completed", "succeeded", turn.turn_id
                    )

            await send(assistant_message_payload(
                assistant_message.to_payload(),
                metrics_dict,
                memory_used=memory_used,
            ))

            timer.stop("response_delivery")

            log.info("turn.completed", status="succeeded", **timer.to_dict())

            turn.status = TurnStatus.COMPLETED

            enriched = build_visual_context(visual)
            session.visual_contexts.append(enriched)

            if self._persistence_repo is not None:
                if hasattr(self._persistence_repo, "on_turn_completed"):
                    self._persistence_repo.on_turn_completed(
                        session_id=session_id,
                        turn_id=turn.turn_id,
                        transcript=turn.transcript,
                        response_text=turn.response_text,
                        transcription_duration_ms=turn.transcription_duration_ms,
                        vision_duration_ms=turn.vision_duration_ms,
                        total_duration_ms=turn.total_duration_ms,
                    )
                if hasattr(self._persistence_repo, "on_pipeline_event"):
                    self._persistence_repo.on_pipeline_event(
                        session_id, "conversation", "turn.completed", "succeeded", turn.turn_id
                    )

            session.current_turn = None
            await send(status_payload(ConversationPhase.LISTENING))

            detector = self._detectors.get(session_id)
            if detector is not None:
                detector.reset()

    def fail_turn(self, session_id: str, error: PipelineError | None) -> None:
        session = self._store.get_session(session_id)
        if session is None:
            return

        turn = session.current_turn
        if turn is None:
            return

        turn.status = TurnStatus.FAILED

        if self._persistence_repo is not None:
            if hasattr(self._persistence_repo, "on_turn_failed"):
                self._persistence_repo.on_turn_failed(session_id, turn.turn_id)
            if hasattr(self._persistence_repo, "on_pipeline_event"):
                self._persistence_repo.on_pipeline_event(
                    session_id, "conversation", "turn.failed", "failed", turn.turn_id
                )

        if error is not None:
            log = pipeline_logger(str(error.step), session_id=session_id, turn_id=turn.turn_id)
            log.error(
                "turn.failed",
                status="failed",
                error_code=str(error.code),
                error=error.message,
            )

        session.current_turn = None

        detector = self._detectors.get(session_id)
        if detector is not None:
            detector.reset()
