from __future__ import annotations

import json

import pytest

from app.core.errors import PipelineError
from app.protocol.events import ClientEventType
from app.protocol.payloads import parse_client_message


def test_parse_end_utterance() -> None:
    """Control event end_utterance parses."""
    raw = json.dumps({"type": "end_utterance"})
    event_type, payload = parse_client_message(raw)
    assert event_type == ClientEventType.END_UTTERANCE
    assert payload["type"] == "end_utterance"


def test_parse_stop() -> None:
    """Control event stop parses."""
    raw = json.dumps({"type": "stop"})
    event_type, payload = parse_client_message(raw)
    assert event_type == ClientEventType.STOP


def test_parse_ping() -> None:
    """Control event ping parses."""
    raw = json.dumps({"type": "ping"})
    event_type, payload = parse_client_message(raw)
    assert event_type == ClientEventType.PING


def test_parse_audio_chunk_valid() -> None:
    """Valid audio_chunk parses."""
    raw = json.dumps({
        "type": "audio_chunk",
        "data": "base64data",
        "mimeType": "audio/webm",
        "hasSpeech": True,
    })
    event_type, payload = parse_client_message(raw)
    assert event_type == ClientEventType.AUDIO_CHUNK
    assert payload["data"] == "base64data"
    assert payload["mimeType"] == "audio/webm"
    assert payload["hasSpeech"] is True


def test_parse_audio_chunk_default_has_speech() -> None:
    """audio_chunk defaults hasSpeech to True."""
    raw = json.dumps({
        "type": "audio_chunk",
        "data": "x",
        "mimeType": "audio/webm",
    })
    _, payload = parse_client_message(raw)
    assert payload["hasSpeech"] is True


def test_parse_video_frame_valid() -> None:
    """Valid video_frame parses."""
    raw = json.dumps({
        "type": "video_frame",
        "data": "base64imagedata",
        "mimeType": "image/jpeg",
    })
    event_type, payload = parse_client_message(raw)
    assert event_type == ClientEventType.VIDEO_FRAME
    assert payload["data"] == "base64imagedata"
    assert payload["mimeType"] == "image/jpeg"


def test_parse_invalid_json_raises() -> None:
    """Invalid JSON raises PipelineError."""
    with pytest.raises(PipelineError) as exc_info:
        parse_client_message("not json")
    assert str(exc_info.value.step) == "transport"
    assert "valid" in exc_info.value.message.lower() or "json" in exc_info.value.message.lower()


def test_parse_non_dict_raises() -> None:
    """Non-object JSON raises PipelineError."""
    with pytest.raises(PipelineError) as exc_info:
        parse_client_message("[1, 2, 3]")
    assert "object" in exc_info.value.message.lower()


def test_parse_unsupported_event_raises() -> None:
    """Unsupported event type raises PipelineError."""
    with pytest.raises(PipelineError) as exc_info:
        parse_client_message(json.dumps({"type": "unknown_event"}))
    assert "unsupported" in exc_info.value.message.lower()


def test_parse_audio_chunk_missing_data_raises() -> None:
    """audio_chunk without data raises."""
    with pytest.raises(PipelineError) as exc_info:
        parse_client_message(json.dumps({
            "type": "audio_chunk",
            "mimeType": "audio/webm",
        }))
    assert "audio" in exc_info.value.message.lower() or "chunk" in exc_info.value.message.lower()


def test_parse_audio_chunk_missing_mime_raises() -> None:
    """audio_chunk without mimeType raises."""
    with pytest.raises(PipelineError) as exc_info:
        parse_client_message(json.dumps({
            "type": "audio_chunk",
            "data": "x",
        }))
    assert "mime" in exc_info.value.message.lower()
