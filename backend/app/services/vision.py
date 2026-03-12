from __future__ import annotations

import asyncio
import base64
import json
from time import perf_counter

from openai import AsyncOpenAI

from ..core.config import settings
from ..core.errors import PipelineError
from ..core.logging import pipeline_logger
from ..models import VisionResult
from ..protocol.events import ErrorCode, PipelineStep

ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
MAX_FRAME_BYTES = 10 * 1024 * 1024  # 10 MB

VISION_PROMPT = """Analyze this image for a conversational visual assistant.
Return a JSON object with exactly these keys:

{
  "labels": ["up to 5 short scene or item labels"],
  "ocr_text": "all clearly visible text, or empty string if none",
  "objects": ["up to 3 main objects currently visible"]
}

Rules:
- Return ONLY valid JSON.
- Keep labels and object names short and concrete.
- Prefer what is clearly visible over guessing.
- If text is unclear, omit it rather than hallucinating it.
- Do not include explanations or markdown.
"""

STUB_RESULT = VisionResult(
    labels=["laptop", "desk", "keyboard"],
    ocr_text="Sample Text",
    objects=["monitor", "cup"],
    label_count=3,
    object_count=2,
    duration_ms=30.0,
)


class VisionService:
    def __init__(self) -> None:
        self._client: AsyncOpenAI | None = None

        if settings.vision_stub:
            return

        if settings.openai_configured:
            self._client = AsyncOpenAI(api_key=settings.openai_api_key)

    async def analyze(
        self,
        *,
        session_id: str,
        turn_id: str = "",
        frame_bytes: bytes,
        mime_type: str,
    ) -> VisionResult:
        log = pipeline_logger(PipelineStep.VISION, session_id=session_id, turn_id=turn_id)
        self._validate_frame(frame_bytes, mime_type, session_id, turn_id)

        if settings.vision_force_error:
            raise PipelineError(
                step=PipelineStep.VISION,
                code=ErrorCode.VISION_PROVIDER_ERROR,
                message="Vision error forced by VISION_FORCE_ERROR=true (for testing).",
            )

        if settings.vision_stub:
            log.info("vision.completed", status="stub")
            return STUB_RESULT

        if self._client is None:
            raise PipelineError(
                step=PipelineStep.VISION,
                code=ErrorCode.PROVIDER_UNCONFIGURED,
                message="Vision provider is not configured. Set OPENAI_API_KEY.",
            )

        started = perf_counter()
        log.info("vision.started", status="started", frame_bytes=len(frame_bytes), mime_type=mime_type)

        b64 = base64.b64encode(frame_bytes).decode("utf-8")

        try:
            async with asyncio.timeout(settings.vision_timeout_seconds):
                response = await self._client.chat.completions.create(
                    model=settings.vision_model,
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": VISION_PROMPT},
                                {
                                    "type": "image_url",
                                    "image_url": {"url": f"data:{mime_type};base64,{b64}"},
                                },
                            ],
                        }
                    ],
                    max_tokens=300,
                )
        except TimeoutError as exc:
            duration = (perf_counter() - started) * 1000
            log.error(
                "vision.failed",
                status="failed",
                duration_ms=round(duration, 2),
                error_code=ErrorCode.VISION_TIMEOUT,
                exc_info=True,
            )
            raise PipelineError(
                step=PipelineStep.VISION,
                code=ErrorCode.VISION_TIMEOUT,
                message="The vision request timed out.",
            ) from exc
        except Exception as exc:
            duration = (perf_counter() - started) * 1000
            log.error(
                "vision.failed",
                status="failed",
                duration_ms=round(duration, 2),
                error_code=ErrorCode.VISION_PROVIDER_ERROR,
                error=str(exc),
                exc_info=True,
            )
            raise PipelineError(
                step=PipelineStep.VISION,
                code=ErrorCode.VISION_PROVIDER_ERROR,
                message=f"The vision provider returned an error: {exc}",
            ) from exc

        duration = (perf_counter() - started) * 1000
        content = (response.choices[0].message.content or "").strip()

        labels: list[str] = []
        ocr_text = ""
        objects: list[str] = []

        data: dict[str, object] = {}

        try:
            data = json.loads(content)
        except (json.JSONDecodeError, TypeError):
            cleaned = content.strip()

            if cleaned.startswith("```"):
                if cleaned.startswith("```json"):
                    cleaned = cleaned[len("```json"):].strip()
                else:
                    cleaned = cleaned[len("```"):].strip()

                if cleaned.endswith("```"):
                    cleaned = cleaned[:-3].strip()

            try:
                data = json.loads(cleaned)
            except (json.JSONDecodeError, TypeError):
                log.warning("vision.parse_failed", status="invalid_json", raw_content_preview=content[:300])
                data = {}

        labels = _ensure_list(data.get("labels", []))[:5]
        ocr_text = str(data.get("ocr_text", "") or "").strip()
        objects = _ensure_list(data.get("objects", []))[:3]

        result = VisionResult(
            labels=labels,
            ocr_text=ocr_text,
            objects=objects,
            label_count=len(labels),
            object_count=len(objects),
            duration_ms=round(duration, 2),
        )

        log.info(
            "vision.completed",
            status="succeeded",
            duration_ms=result.duration_ms,
            label_count=result.label_count,
            object_count=result.object_count,
            has_ocr=bool(ocr_text),
        )
        return result

    def _validate_frame(
        self,
        frame_bytes: bytes,
        mime_type: str,
        session_id: str,
        turn_id: str,
    ) -> None:
        log = pipeline_logger(PipelineStep.FRAME_VALIDATION, session_id=session_id, turn_id=turn_id)

        if mime_type not in ALLOWED_MIME_TYPES:
            log.warning("frame.invalid", status="rejected", mime_type=mime_type)
            raise PipelineError(
                step=PipelineStep.FRAME_VALIDATION,
                code=ErrorCode.INVALID_FRAME_FORMAT,
                message=f"Unsupported frame MIME type: {mime_type}. Expected one of {ALLOWED_MIME_TYPES}.",
            )

        if len(frame_bytes) > MAX_FRAME_BYTES:
            log.warning("frame.invalid", status="rejected", frame_bytes=len(frame_bytes), max_bytes=MAX_FRAME_BYTES)
            raise PipelineError(
                step=PipelineStep.FRAME_VALIDATION,
                code=ErrorCode.INVALID_FRAME_FORMAT,
                message=f"Frame size ({len(frame_bytes)} bytes) exceeds the maximum ({MAX_FRAME_BYTES} bytes).",
            )

        log.debug("frame.validated", status="validated", frame_bytes=len(frame_bytes), mime_type=mime_type)


def _ensure_list(val: object) -> list[str]:
    if isinstance(val, list):
        return [str(x) for x in val if x]
    return []
