"""
Lightweight stage timer for pipeline turns.
"""

from __future__ import annotations

from time import perf_counter


class TurnTimer:
    def __init__(self) -> None:
        self._stages: dict[str, float] = {}
        self._active: dict[str, float] = {}
        self._created_at = perf_counter()

    def start(self, stage: str) -> None:
        self._active[stage] = perf_counter()

    def stop(self, stage: str) -> float:
        elapsed_ms = round((perf_counter() - self._active.pop(stage)) * 1000, 2)
        self._stages[stage] = elapsed_ms
        return elapsed_ms

    @property
    def total_ms(self) -> float:
        return round((perf_counter() - self._created_at) * 1000, 2)

    def to_dict(self) -> dict[str, float]:
        result = dict(self._stages)
        result["total_ms"] = self.total_ms
        return result

    def to_camel_case_dict(self) -> dict[str, float]:
        mapping = {
            "audio_preparation": "audioPreparationMs",
            "transcription": "transcriptionMs",
            "frame_retrieval": "frameRetrievalMs",
            "vision": "visionMs",
            "response_composition": "responseCompositionMs",
            "response_delivery": "responseDeliveryMs",
            "total_ms": "totalMs",
        }
        raw = self.to_dict()
        return {mapping.get(k, k): v for k, v in raw.items()}
