from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..protocol.events import ErrorCode, PipelineStep, ServerEventType


@dataclass(frozen=True, slots=True)
class ErrorMeta:
    user_message: str
    retryable: bool


ERROR_REGISTRY: dict[ErrorCode, ErrorMeta] = {
    # transport
    ErrorCode.INVALID_JSON: ErrorMeta("Invalid message format.", False),
    ErrorCode.UNSUPPORTED_EVENT: ErrorMeta("Unsupported action.", False),
    ErrorCode.UNEXPECTED_SERVER_ERROR: ErrorMeta("An unexpected server error occurred.", True),

    # audio_capture
    ErrorCode.MISSING_AUDIO_CHUNK: ErrorMeta("Audio data was missing.", False),
    ErrorCode.MISSING_AUDIO_MIME_TYPE: ErrorMeta("Audio format information was missing.", False),
    ErrorCode.INVALID_AUDIO_CHUNK: ErrorMeta("Audio data could not be processed.", False),
    ErrorCode.EMPTY_AUDIO_BUFFER: ErrorMeta("No audio was recorded for this turn.", True),

    # video_capture
    ErrorCode.MISSING_FRAME: ErrorMeta("Video frame data was missing.", False),
    ErrorCode.MISSING_FRAME_MIME_TYPE: ErrorMeta("Video frame format was missing.", False),
    ErrorCode.INVALID_FRAME: ErrorMeta("Video frame could not be processed.", False),
    ErrorCode.FRAME_MISSING: ErrorMeta("No recent video frame was available.", True),

    # conversation
    ErrorCode.TURN_IN_PROGRESS: ErrorMeta("A response is already being generated.", False),

    # transcription
    ErrorCode.PROVIDER_UNCONFIGURED: ErrorMeta("The service is not properly configured.", False),
    ErrorCode.TRANSCRIPTION_TIMEOUT: ErrorMeta("Speech recognition took too long. Please try again.", True),
    ErrorCode.TRANSCRIPTION_PROVIDER_ERROR: ErrorMeta("Speech recognition encountered an error. Please try again.", True),
    ErrorCode.EMPTY_TRANSCRIPT: ErrorMeta("No speech was detected. Please try speaking again.", True),

    # speech_detection
    ErrorCode.SPEECH_TOO_SHORT: ErrorMeta("Your speech was too short to process.", True),
    ErrorCode.TURN_TIMEOUT: ErrorMeta("The turn timed out. Please try again.", True),

    # frame_validation
    ErrorCode.INVALID_FRAME_FORMAT: ErrorMeta("The video frame format is not supported.", False),

    # vision
    ErrorCode.VISION_TIMEOUT: ErrorMeta("Image analysis took too long. Please try again.", True),
    ErrorCode.VISION_PROVIDER_ERROR: ErrorMeta("Image analysis encountered an error. Please try again.", True),
    ErrorCode.EMPTY_RESPONSE: ErrorMeta("No visual information could be extracted.", True),

    # response_composition
    ErrorCode.RESPONSE_COMPOSITION_FAILED: ErrorMeta("Failed to compose a response. Please try again.", True),
}

FALLBACK_META = ErrorMeta("An unexpected error occurred.", False)


@dataclass(slots=True)
class PipelineError(Exception):
    step: PipelineStep | str
    code: ErrorCode | str
    message: str
    details: dict[str, Any] = field(default_factory=dict)
    retryable: bool | None = None

    @property
    def user_message(self) -> str:
        meta = ERROR_REGISTRY.get(self.code, FALLBACK_META) if isinstance(self.code, ErrorCode) else FALLBACK_META
        return meta.user_message

    @property
    def is_retryable(self) -> bool:
        if self.retryable is not None:
            return self.retryable
        meta = ERROR_REGISTRY.get(self.code, FALLBACK_META) if isinstance(self.code, ErrorCode) else FALLBACK_META
        return meta.retryable

    def to_payload(
        self,
        *,
        session_id: str | None = None,
        turn_id: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "type": str(ServerEventType.PIPELINE_ERROR),
            "code": str(self.code),
            "step": str(self.step),
            "message": self.user_message,
            "retryable": self.is_retryable,
        }
        if session_id is not None:
            payload["sessionId"] = session_id
        if turn_id is not None:
            payload["turnId"] = turn_id
        return payload
