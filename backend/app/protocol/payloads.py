from __future__ import annotations

import json
from typing import Any, TypedDict

from .events import (
    ClientEventType,
    ConversationPhase,
    ErrorCode,
    PipelineStep,
    ServerEventType,
)

class AudioChunkPayload(TypedDict):
    type: str
    data: str
    mimeType: str
    hasSpeech: bool


class VideoFramePayload(TypedDict):
    type: str
    data: str
    mimeType: str


class ControlPayload(TypedDict):
    """end_utterance, stop, ping — no extra fields required."""
    type: str


ParsedClientMessage = AudioChunkPayload | VideoFramePayload | ControlPayload


def parse_client_message(raw: str) -> tuple[ClientEventType, ParsedClientMessage]:
    from ..core.errors import PipelineError

    try:
        message: dict[str, Any] = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        raise PipelineError(
            step=PipelineStep.TRANSPORT,
            code=ErrorCode.INVALID_JSON,
            message="The client message was not valid JSON.",
        ) from exc

    if not isinstance(message, dict):
        raise PipelineError(
            step=PipelineStep.TRANSPORT,
            code=ErrorCode.INVALID_JSON,
            message="The client message must be a JSON object.",
        )

    raw_type = message.get("type")

    try:
        event_type = ClientEventType(raw_type)
    except (ValueError, KeyError):
        raise PipelineError(
            step=PipelineStep.TRANSPORT,
            code=ErrorCode.UNSUPPORTED_EVENT,
            message=f"Unsupported event type: {raw_type}",
        )

    if event_type == ClientEventType.AUDIO_CHUNK:
        return event_type, _validate_audio_chunk(message)

    if event_type == ClientEventType.VIDEO_FRAME:
        return event_type, _validate_video_frame(message)

    return event_type, ControlPayload(type=str(event_type))


def _validate_audio_chunk(message: dict[str, Any]) -> AudioChunkPayload:
    from ..core.errors import PipelineError

    data = message.get("data")
    mime_type = message.get("mimeType")

    if not isinstance(data, str) or not data:
        raise PipelineError(
            step=PipelineStep.AUDIO_CAPTURE,
            code=ErrorCode.MISSING_AUDIO_CHUNK,
            message="Audio chunk payload is missing.",
        )
    if not isinstance(mime_type, str) or not mime_type:
        raise PipelineError(
            step=PipelineStep.AUDIO_CAPTURE,
            code=ErrorCode.MISSING_AUDIO_MIME_TYPE,
            message="Audio chunk MIME type is missing.",
        )

    has_speech = message.get("hasSpeech", True)
    if not isinstance(has_speech, bool):
        has_speech = True

    return AudioChunkPayload(
        type=ClientEventType.AUDIO_CHUNK,
        data=data,
        mimeType=mime_type,
        hasSpeech=has_speech,
    )


def _validate_video_frame(message: dict[str, Any]) -> VideoFramePayload:
    from ..core.errors import PipelineError

    data = message.get("data")
    mime_type = message.get("mimeType")

    if not isinstance(data, str) or not data:
        raise PipelineError(
            step=PipelineStep.VIDEO_CAPTURE,
            code=ErrorCode.MISSING_FRAME,
            message="Video frame payload is missing.",
        )
    if not isinstance(mime_type, str) or not mime_type:
        raise PipelineError(
            step=PipelineStep.VIDEO_CAPTURE,
            code=ErrorCode.MISSING_FRAME_MIME_TYPE,
            message="Video frame MIME type is missing.",
        )

    return VideoFramePayload(
        type=ClientEventType.VIDEO_FRAME,
        data=data,
        mimeType=mime_type,
    )


def session_ready_payload(session_id: str) -> dict[str, Any]:
    return {
        "type": ServerEventType.SESSION_READY,
        "sessionId": session_id,
        "status": ConversationPhase.LISTENING,
    }


def status_payload(phase: ConversationPhase) -> dict[str, Any]:
    return {
        "type": ServerEventType.STATUS,
        "phase": str(phase),
    }


def pong_payload(session_id: str) -> dict[str, Any]:
    return {
        "type": ServerEventType.PONG,
        "sessionId": session_id,
    }


def user_message_payload(message_dict: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": ServerEventType.USER_MESSAGE,
        "message": message_dict,
    }


def assistant_message_payload(
    message_dict: dict[str, Any],
    metrics: dict[str, float],
    *,
    memory_used: bool = False,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "type": ServerEventType.ASSISTANT_MESSAGE,
        "message": message_dict,
        "metrics": metrics,
    }
    if memory_used:
        payload["memoryUsed"] = True
    return payload


def speech_ended_payload(
    reason: str,
    metrics: dict[str, Any],
) -> dict[str, Any]:
    return {
        "type": ServerEventType.SPEECH_ENDED,
        "reason": reason,
        "metrics": metrics,
    }


def turn_metrics_payload(
    session_id: str,
    turn_id: str,
    metrics: dict[str, float],
) -> dict[str, Any]:
    return {
        "type": ServerEventType.TURN_METRICS,
        "sessionId": session_id,
        "turnId": turn_id,
        "metrics": metrics,
    }
