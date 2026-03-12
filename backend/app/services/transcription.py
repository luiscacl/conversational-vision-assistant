"""
Transcription service using OpenAI Audio API.
"""

from __future__ import annotations

import asyncio
from io import BytesIO
from time import perf_counter

from openai import AsyncOpenAI

from ..core.config import settings
from ..core.errors import PipelineError
from ..core.logging import pipeline_logger
from ..protocol.events import ErrorCode, PipelineStep

STUB_TRANSCRIPT = "This is a stub transcript for local development."


class TranscriptionService:
    def __init__(self) -> None:
        self._client: AsyncOpenAI | None = None

        if settings.transcription_stub:
            return

        if settings.openai_configured:
            self._client = AsyncOpenAI(api_key=settings.openai_api_key)

    async def transcribe(
        self,
        *,
        session_id: str,
        turn_id: str = "",
        audio_bytes: bytes,
        mime_type: str,
    ) -> dict[str, object]:
        log = pipeline_logger(PipelineStep.TRANSCRIPTION, session_id=session_id, turn_id=turn_id)

        if settings.transcription_stub:
            log.info("transcription.completed", status="stub")
            return {"text": STUB_TRANSCRIPT, "duration_ms": 50.0}

        if self._client is None:
            raise PipelineError(
                step=PipelineStep.TRANSCRIPTION,
                code=ErrorCode.PROVIDER_UNCONFIGURED,
                message="Transcription provider is not configured. Set OPENAI_API_KEY.",
            )

        started = perf_counter()
        log.info("transcription.started", status="started", audio_bytes=len(audio_bytes), mime_type=mime_type)

        file_obj = BytesIO(audio_bytes)
        ext = "webm" if "webm" in mime_type else "mp3" if "mp3" in mime_type else "wav"
        file_obj.name = f"audio.{ext}"

        try:
            async with asyncio.timeout(settings.transcription_timeout_seconds):
                response = await self._client.audio.transcriptions.create(
                    model=settings.transcription_model,
                    file=file_obj,
                    language=settings.transcription_language or None,
                )
        except TimeoutError as exc:
            duration = (perf_counter() - started) * 1000
            log.error(
                "transcription.failed",
                status="failed",
                duration_ms=round(duration, 2),
                error_code=ErrorCode.TRANSCRIPTION_TIMEOUT,
                exc_info=True,
            )
            raise PipelineError(
                step=PipelineStep.TRANSCRIPTION,
                code=ErrorCode.TRANSCRIPTION_TIMEOUT,
                message="The transcription request timed out.",
            ) from exc
        except Exception as exc:
            duration = (perf_counter() - started) * 1000
            log.error(
                "transcription.failed",
                status="failed",
                duration_ms=round(duration, 2),
                error_code=ErrorCode.TRANSCRIPTION_PROVIDER_ERROR,
                error=str(exc),
                exc_info=True,
            )
            raise PipelineError(
                step=PipelineStep.TRANSCRIPTION,
                code=ErrorCode.TRANSCRIPTION_PROVIDER_ERROR,
                message=str(exc),
            ) from exc

        text = (response.text or "").strip()
        duration = (perf_counter() - started) * 1000

        if not text:
            log.error(
                "transcription.failed",
                status="failed",
                duration_ms=round(duration, 2),
                error_code=ErrorCode.EMPTY_TRANSCRIPT,
            )
            raise PipelineError(
                step=PipelineStep.TRANSCRIPTION,
                code=ErrorCode.EMPTY_TRANSCRIPT,
                message="The transcription step completed but returned empty text.",
            )

        log.info(
            "transcription.completed",
            status="succeeded",
            duration_ms=round(duration, 2),
            transcript_length=len(text),
        )
        return {"text": text, "duration_ms": duration}
