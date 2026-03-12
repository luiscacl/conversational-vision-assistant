from __future__ import annotations

import asyncio
from dataclasses import dataclass

from openai import AsyncOpenAI

from ..core.config import settings
from ..core.logging import pipeline_logger
from ..protocol.events import PipelineStep

from .memory_service import CompositionInput


def _build_system_prompt() -> str:
    return """You are a helpful visual assistant. The user is showing you images via camera and asking questions.

RULES:
- Answer ONLY based on the context provided. Do not invent or assume information.
- If the context does not contain enough information to answer, say so honestly and suggest what might help.
- Be concise and natural. One or two sentences usually suffice.
- For "what am I looking at?" or "what do you see?", describe what's visible.
- For "what are the specs?", use any visible text or labels (e.g. model numbers, specs on a product).
- For memory questions ("do you remember...", "what did I show you"), use the prior context.
- For comparisons, briefly contrast the previous item with the current one.
- Do not repeat the user's question back. Just answer."""


def _build_user_prompt(ctx: CompositionInput) -> str:
    parts = [
        "## User question",
        ctx.user_transcript,
        "",
        "## Current frame (what the user is showing now)",
        f"- Summary: {ctx.current_visual_summary}",
    ]
    if ctx.current_labels:
        parts.append(f"- Labels: {', '.join(ctx.current_labels)}")
    if ctx.current_objects:
        parts.append(f"- Objects: {', '.join(ctx.current_objects)}")
    if ctx.current_ocr_text:
        parts.append(f'- Visible text: "{ctx.current_ocr_text[:300]}"')

    if ctx.mode in ("memory_reference", "compare"):
        parts.extend([
            "",
            "## Prior context (from earlier in the conversation)",
            f"- Turn: {ctx.turn_label}",
            f"- What was shown: {ctx.prior_visual_summary}",
            f"- What I said then: \"{ctx.prior_response}\"",
        ])

    if ctx.named_anchors_summary:
        parts.extend([
            "",
            "## Named entities the user introduced",
            ctx.named_anchors_summary,
        ])

    parts.append("")
    parts.append("Respond naturally to the user's question using only the context above.")
    return "\n".join(parts)


def _build_deterministic_fallback(ctx: CompositionInput) -> str:
    if ctx.fallback_text:
        return ctx.fallback_text

    parts = []
    if ctx.current_ocr_text:
        parts.append(f'There is some text visible: "{ctx.current_ocr_text[:200]}".')
    if ctx.current_labels:
        parts.append(f"I can see: {', '.join(ctx.current_labels)}.")
    if ctx.current_objects:
        parts.append(f"The main objects detected are: {', '.join(ctx.current_objects)}.")

    if ctx.mode in ("memory_reference", "compare"):
        parts.append(f"In the {ctx.turn_label} turn, you showed: {ctx.prior_visual_summary}.")
        parts.append(f"I responded: \"{ctx.prior_response}\".")
        if ctx.mode == "compare":
            parts.append(f"Now you're showing: {ctx.current_visual_summary}.")

    if not parts:
        return (
            "I couldn't identify anything specific in the current frame. "
            "Try pointing the camera at an object or text."
        )
    return " ".join(parts)


@dataclass(slots=True)
class LLMResponseService:
    async def generate(self, ctx: CompositionInput, *, session_id: str = "", turn_id: str = "") -> str:
        log = pipeline_logger(PipelineStep.RESPONSE_COMPOSITION, session_id=session_id, turn_id=turn_id)

        if settings.response_stub:
            return _build_deterministic_fallback(ctx)

        if not settings.openai_configured:
            log.warning("response.stub_fallback", reason="No OpenAI API key")
            return _build_deterministic_fallback(ctx)

        client = AsyncOpenAI(api_key=settings.openai_api_key)
        system = _build_system_prompt()
        user = _build_user_prompt(ctx)

        try:
            async with asyncio.timeout(settings.response_timeout_seconds):
                response = await client.chat.completions.create(
                    model=settings.response_model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    max_tokens=300,
                )
        except TimeoutError:
            log.warning("response.timeout", status="fallback")
            return _build_deterministic_fallback(ctx)
        except Exception as exc:
            log.warning("response.provider_error", error=str(exc), status="fallback")
            return _build_deterministic_fallback(ctx)

        content = (response.choices[0].message.content or "").strip()
        if not content:
            return _build_deterministic_fallback(ctx)
        return content
