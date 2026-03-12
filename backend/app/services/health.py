"""
- liveness() - zero cost, confirms the process is running
- readiness() - checks critical dependencies (transcription + vision)
- detailed() - readiness + runtime metrics + app metadata
"""

from __future__ import annotations

from time import perf_counter
from typing import Any

from ..core.config import settings
from ..core.logging import pipeline_logger
from ..models import utc_now_iso
from ..protocol.events import ComponentStatus, PipelineStep

DEGRADED_LATENCY_THRESHOLD_MS = 5000


class HealthService:
    def liveness(self) -> dict[str, Any]:
        return {"status": "alive", "timestamp": utc_now_iso()}

    async def readiness(self) -> tuple[dict[str, Any], int]:
        components: dict[str, dict[str, Any]] = {
            "api": {"status": ComponentStatus.HEALTHY, "check_type": "process"},
        }
        components["transcription_provider"] = self._check_transcription()
        components["vision_provider"] = self._check_vision()
        payload, status_code = self._build_response(components)

        log = pipeline_logger(PipelineStep.HEALTH)
        log.info(
            "health.checked",
            status="succeeded" if status_code == 200 else "failed",
            overall=payload["status"],
            transcription=components["transcription_provider"]["status"],
            vision=components["vision_provider"]["status"],
        )
        return payload, status_code

    async def detailed(self, *, active_sessions: int) -> tuple[dict[str, Any], int]:
        payload, status_code = await self.readiness()
        payload["app"] = settings.app_name
        payload["environment"] = settings.environment
        payload["version"] = "1.0.0"
        payload["components"]["session_manager"] = {
            "status": ComponentStatus.HEALTHY,
            "check_type": "runtime",
            "active_sessions": active_sessions,
        }
        return payload, status_code

    def _check_transcription(self) -> dict[str, Any]:
        if settings.transcription_stub:
            return {
                "status": ComponentStatus.STUB,
                "check_type": "config_validation",
                "message": "Running in stub mode (TRANSCRIPTION_STUB=true).",
            }

        if not settings.openai_configured:
            return {
                "status": ComponentStatus.UNCONFIGURED,
                "check_type": "config_validation",
                "error": "OPENAI_API_KEY is not set.",
            }

        if settings.openai_skip_health_verify:
            return {
                "status": ComponentStatus.HEALTHY,
                "check_type": "config_validation",
                "provider": "openai_transcription",
                "model": settings.transcription_model,
                "message": "API key configured (verification skipped via OPENAI_SKIP_HEALTH_VERIFY).",
            }

        started = perf_counter()
        try:
            from openai import OpenAI
            client = OpenAI(api_key=settings.openai_api_key)
            list(client.models.list())
            latency_ms = (perf_counter() - started) * 1000
            return {
                "status": self._classify_latency(latency_ms),
                "check_type": "synthetic",
                "provider": "openai_transcription",
                "model": settings.transcription_model,
                "latency_ms": round(latency_ms, 2),
            }
        except Exception as exc:
            latency_ms = (perf_counter() - started) * 1000
            return {
                "status": ComponentStatus.DOWN,
                "check_type": "synthetic",
                "provider": "openai_transcription",
                "model": settings.transcription_model,
                "latency_ms": round(latency_ms, 2),
                "error": str(exc),
            }

    def _check_vision(self) -> dict[str, Any]:
        if settings.vision_stub:
            return {
                "status": ComponentStatus.STUB,
                "check_type": "config_validation",
                "message": "Running in stub mode (VISION_STUB=true).",
            }

        if not settings.openai_configured:
            return {
                "status": ComponentStatus.UNCONFIGURED,
                "check_type": "config_validation",
                "error": "OPENAI_API_KEY is not set.",
            }

        if settings.openai_skip_health_verify:
            return {
                "status": ComponentStatus.HEALTHY,
                "check_type": "config_validation",
                "provider": "openai_vision",
                "model": settings.vision_model,
                "message": "API key configured (verification skipped via OPENAI_SKIP_HEALTH_VERIFY).",
            }

        started = perf_counter()
        try:
            from openai import OpenAI
            client = OpenAI(api_key=settings.openai_api_key)
            list(client.models.list())
            latency_ms = (perf_counter() - started) * 1000
            return {
                "status": self._classify_latency(latency_ms),
                "check_type": "synthetic",
                "provider": "openai_vision",
                "model": settings.vision_model,
                "latency_ms": round(latency_ms, 2),
            }
        except Exception as exc:
            latency_ms = (perf_counter() - started) * 1000
            return {
                "status": ComponentStatus.DOWN,
                "check_type": "synthetic",
                "provider": "openai_vision",
                "model": settings.vision_model,
                "latency_ms": round(latency_ms, 2),
                "error": str(exc),
            }

    @staticmethod
    def _classify_latency(latency_ms: float) -> ComponentStatus:
        if latency_ms > DEGRADED_LATENCY_THRESHOLD_MS:
            return ComponentStatus.DEGRADED
        return ComponentStatus.HEALTHY

    @staticmethod
    def _build_response(
        components: dict[str, dict[str, Any]],
    ) -> tuple[dict[str, Any], int]:
        statuses = {c["status"] for c in components.values()}

        if statuses <= {ComponentStatus.HEALTHY, ComponentStatus.STUB}:
            overall = ComponentStatus.HEALTHY
        elif ComponentStatus.DOWN in statuses or ComponentStatus.UNCONFIGURED in statuses:
            overall = "unhealthy"
        else:
            overall = ComponentStatus.DEGRADED

        status_code = 200 if overall in (ComponentStatus.HEALTHY, ComponentStatus.DEGRADED) else 503

        return {
            "status": overall,
            "timestamp": utc_now_iso(),
            "components": components,
        }, status_code
