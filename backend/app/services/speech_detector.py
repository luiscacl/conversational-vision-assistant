"""
- inactivity_timeout_s: silence after speech triggers turn end.
- min_speech_duration_s: prevents firing on noise blips.
- max_turn_duration_s: hard cap so turns cannot run forever.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class SpeechDetector:
    inactivity_timeout_s: float = 1.1
    min_speech_duration_s: float = 0.3
    max_turn_duration_s: float = 30.0

    turn_started_at: float | None = field(default=None, repr=False)
    first_speech_at: float | None = field(default=None, repr=False)
    last_speech_at: float | None = field(default=None, repr=False)
    chunk_count: int = field(default=0, repr=False)
    speech_chunk_count: int = field(default=0, repr=False)
    ended: bool = field(default=False, repr=False)

    def on_chunk(self, has_speech: bool, now: float) -> str | None:
        """Process one audio chunk and return the end reason or None"""
        if self.ended:
            return None

        if self.turn_started_at is None:
            self.turn_started_at = now

        self.chunk_count += 1

        if has_speech:
            self.speech_chunk_count += 1
            if self.first_speech_at is None:
                self.first_speech_at = now
            self.last_speech_at = now

        if self.turn_started_at is not None and (now - self.turn_started_at) >= self.max_turn_duration_s:
            self.ended = True
            return "max_duration"

        if (
            self.first_speech_at is not None
            and self.last_speech_at is not None
            and (self.last_speech_at - self.first_speech_at) >= self.min_speech_duration_s
            and (now - self.last_speech_at) >= self.inactivity_timeout_s
        ):
            self.ended = True
            return "inactivity"

        return None

    def reset(self) -> None:
        self.turn_started_at = None
        self.first_speech_at = None
        self.last_speech_at = None
        self.chunk_count = 0
        self.speech_chunk_count = 0
        self.ended = False

    def metrics(self) -> dict[str, Any]:
        speech_duration_s: float | None = None
        if self.first_speech_at is not None and self.last_speech_at is not None:
            speech_duration_s = round(self.last_speech_at - self.first_speech_at, 3)

        turn_duration_s: float | None = None
        if self.turn_started_at is not None and self.last_speech_at is not None:
            turn_duration_s = round(self.last_speech_at - self.turn_started_at, 3)

        return {
            "chunkCount": self.chunk_count,
            "speechChunkCount": self.speech_chunk_count,
            "speechDurationS": speech_duration_s,
            "turnDurationS": turn_duration_s,
            "inactivityTimeoutS": self.inactivity_timeout_s,
            "minSpeechDurationS": self.min_speech_duration_s,
            "maxTurnDurationS": self.max_turn_duration_s,
        }
