from __future__ import annotations

import asyncio
import base64
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from time import perf_counter, time
from typing import Any, Literal, TypedDict
from uuid import uuid4


class MessageMetadata(TypedDict, total=False):
    turnId: str
    transcriptionMs: float
    visionMs: float


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class TurnStatus(StrEnum):
    COLLECTING = "collecting"
    SPEECH_ENDED = "speech_ended"
    TRANSCRIBING = "transcribing"
    ANALYZING = "analyzing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(slots=True)
class ChatMessage:
    role: Literal["user", "assistant"]
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=utc_now_iso)

    def to_payload(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "role": self.role,
            "text": self.text,
            "createdAt": self.created_at,
            "metadata": self.metadata,
        }


METADATA_TURN_ID = "turnId"
METADATA_TRANSCRIPTION_MS = "transcriptionMs"
METADATA_VISION_MS = "visionMs"


@dataclass(frozen=True, slots=True)
class VisionResult:
    labels: list[str]
    ocr_text: str
    objects: list[str]
    label_count: int
    object_count: int
    duration_ms: float


@dataclass(slots=True)
class VisualContext:
    labels: list[str]
    ocr_text: str
    objects: list[str]
    summary: str
    keywords: list[str]
    confidence: str
    duration_ms: float


@dataclass(slots=True)
class MemoryAnchor:
    alias: str
    entity_type: str
    summary: str
    keywords: list[str]
    turn_id: str | None = None
    visual: VisualContext | None = None


@dataclass(slots=True)
class TurnState:
    turn_id: str
    session_id: str
    status: TurnStatus = TurnStatus.COLLECTING
    started_at: float = field(default_factory=perf_counter)

    audio_chunks: list[bytes] = field(default_factory=list)
    audio_mime_type: str | None = None
    chunk_count: int = 0

    frame_data_url: str | None = None
    frame_bytes: bytes | None = None
    frame_mime_type: str | None = None

    transcript: str | None = None
    response_text: str | None = None

    transcription_duration_ms: float | None = None
    vision_duration_ms: float | None = None
    total_duration_ms: float | None = None

    def append_chunk(self, chunk: bytes, mime_type: str) -> int:
        self.audio_chunks.append(chunk)
        self.audio_mime_type = mime_type
        self.chunk_count += 1
        return self.chunk_count

    def consume_audio(self) -> tuple[bytes, str | None, int]:
        combined = b"".join(self.audio_chunks)
        mime_type = self.audio_mime_type
        count = self.chunk_count
        self.audio_chunks = []
        self.audio_mime_type = None
        self.chunk_count = 0
        return combined, mime_type, count


@dataclass
class SessionState:
    session_id: str
    created_at: str = field(default_factory=utc_now_iso)
    messages: list[ChatMessage] = field(default_factory=list)
    turn_counter: int = 0
    current_turn: TurnState | None = None
    visual_contexts: list["VisualContext"] = field(default_factory=list)
    memory_anchors: dict[str, "MemoryAnchor"] = field(default_factory=dict)

    latest_frame_bytes: bytes | None = None
    latest_frame_mime_type: str | None = None
    latest_frame_received_at: float | None = None

    processing_lock: asyncio.Lock = field(default_factory=asyncio.Lock, init=False, repr=False)

    def add_message(self, message: ChatMessage) -> None:
        self.messages.append(message)

    def add_anchor(self, anchor: MemoryAnchor) -> None:
        key = anchor.alias.strip().lower()
        if key:
            self.memory_anchors[key] = anchor

    def set_latest_frame(self, frame_bytes: bytes, mime_type: str) -> None:
        self.latest_frame_bytes = frame_bytes
        self.latest_frame_mime_type = mime_type
        self.latest_frame_received_at = time()

    def has_fresh_frame(self, max_age_seconds: float) -> bool:
        if self.latest_frame_bytes is None or self.latest_frame_received_at is None:
            return False
        return (time() - self.latest_frame_received_at) <= max_age_seconds

    def latest_frame_data_url(self) -> str | None:
        if self.latest_frame_bytes is None or self.latest_frame_mime_type is None:
            return None
        encoded = base64.b64encode(self.latest_frame_bytes).decode("utf-8")
        return f"data:{self.latest_frame_mime_type};base64,{encoded}"
