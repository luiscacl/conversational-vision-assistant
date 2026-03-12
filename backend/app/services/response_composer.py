from __future__ import annotations

from time import perf_counter

from ..core.logging import pipeline_logger
from ..models import ChatMessage, VisualContext, VisionResult
from ..protocol.events import PipelineStep

from .llm_response import LLMResponseService
from .memory_service import prepare_composition_context


class ResponseComposer:
    def __init__(self, *, llm_service: LLMResponseService | None = None) -> None:
        self._llm = llm_service or LLMResponseService()

    async def compose(
        self,
        *,
        transcript: str,
        visual: VisionResult,
        session_id: str,
        turn_id: str = "",
        history_messages: list[ChatMessage] | None = None,
        visual_history: list[VisualContext | VisionResult] | None = None,
        named_anchors: dict[str, VisualContext | VisionResult] | None = None,
    ) -> dict[str, object]:
        log = pipeline_logger(PipelineStep.RESPONSE_COMPOSITION, session_id=session_id, turn_id=turn_id)
        started = perf_counter()

        history = history_messages or []
        visual_hist = visual_history or []

        log.info(
            "composition.started",
            status="started",
            history_count=len(history),
            visual_history_count=len(visual_hist),
        )

        ctx = prepare_composition_context(
            transcript, history, visual_hist, visual,
            turn_id=turn_id or None,
            named_anchors=named_anchors,
        )

        if ctx.mode in ("recall_named_entity", "insufficient_history"):
            duration = (perf_counter() - started) * 1000
            log.info(
                "composition.completed",
                status="succeeded",
                duration_ms=round(duration, 2),
                response_length=len(ctx.fallback_text),
                used_memory=ctx.memory_used,
            )
            result: dict[str, object] = {
                "text": ctx.fallback_text,
                "duration_ms": duration,
                "memory_used": ctx.memory_used,
            }
            if ctx.anchor_to_store is not None:
                result["anchor_to_store"] = ctx.anchor_to_store
            return result

        text = await self._llm.generate(ctx, session_id=session_id, turn_id=turn_id)
        duration = (perf_counter() - started) * 1000

        log.info(
            "composition.completed",
            status="succeeded",
            duration_ms=round(duration, 2),
            response_length=len(text),
            used_memory=ctx.memory_used,
        )
        return {
            "text": text,
            "duration_ms": duration,
            "memory_used": ctx.memory_used,
        }
