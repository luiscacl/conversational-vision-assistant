from __future__ import annotations

import base64
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .core.config import settings
from .core.errors import PipelineError
from .core.logging import get_logger, pipeline_logger, setup_logging
from .persistence import ConversationRepository, PersistenceFacade, get_session_factory, init_db
from .protocol.events import (
    ClientEventType,
    ConversationPhase,
    ErrorCode,
    PipelineStep,
)
from .protocol.payloads import (
    parse_client_message,
    pong_payload,
    session_ready_payload,
    status_payload,
)
from .services.health import HealthService
from .services.orchestrator import ConversationOrchestrator
from .services.response_composer import ResponseComposer
from .services.transcription import TranscriptionService
from .services.vision import VisionService
from .storage import InMemorySessionStore, PersistentSessionStore

setup_logging()

if settings.persistence_enabled:
    init_db()

app = FastAPI(title=settings.app_name, version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def create_orchestrator() -> ConversationOrchestrator:
    if settings.persistence_enabled:
        session_factory = get_session_factory()
        repo = ConversationRepository(session_factory)
        facade = PersistenceFacade(repo)
        session_store = PersistentSessionStore(facade)
        persistence_repo = facade
    else:
        session_store = InMemorySessionStore()
        persistence_repo = None

    return ConversationOrchestrator(
        session_store=session_store,
        transcription=TranscriptionService(),
        vision=VisionService(),
        composer=ResponseComposer(),
        persistence_repo=persistence_repo,
    )


orchestrator = create_orchestrator()
health_service = HealthService()


@app.get("/")
async def root() -> dict[str, Any]:
    return {
        "name": settings.app_name,
        "status": "ok",
        "health": "/health",
        "health_live": "/health/live",
        "health_ready": "/health/ready",
        "websocket": "/ws",
    }


@app.get("/health/live")
async def health_live() -> JSONResponse:
    return JSONResponse(health_service.liveness())


@app.get("/health/ready")
async def health_ready() -> JSONResponse:
    payload, status_code = await health_service.readiness()
    return JSONResponse(payload, status_code=status_code)


@app.get("/health")
async def health() -> JSONResponse:
    payload, status_code = await health_service.detailed(
        active_sessions=orchestrator.session_count(),
    )
    return JSONResponse(payload, status_code=status_code)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    session = orchestrator.start_session()
    session_id = session.session_id

    async def sender(payload: dict[str, Any]) -> None:
        await safe_send_json(websocket, payload)

    log = get_logger(session_id=session_id, pipeline_step=PipelineStep.CONNECTION)
    log.info("session.created", status="started")
    await safe_send_json(websocket, session_ready_payload(session_id))

    try:
        while True:
            raw_message = await websocket.receive_text()
            await handle_client_message(websocket, session_id, raw_message, sender)
    except WebSocketDisconnect:
        log.info("websocket.disconnected", status="completed")
    except RuntimeError as exc:
        if "not connected" in str(exc).lower() or "accept" in str(exc).lower():
            log.info("websocket.closed", status="completed", detail=str(exc))
        else:
            log.error("websocket.error", status="failed", exc_info=True)
            await safe_send_json(websocket, PipelineError(
                step=PipelineStep.TRANSPORT,
                code=ErrorCode.UNEXPECTED_SERVER_ERROR,
                message="An unexpected server error occurred.",
            ).to_payload(session_id=session_id))
    except Exception:
        log.error("websocket.error", status="failed", exc_info=True)
        await safe_send_json(websocket, PipelineError(
            step=PipelineStep.TRANSPORT,
            code=ErrorCode.UNEXPECTED_SERVER_ERROR,
            message="An unexpected server error occurred.",
        ).to_payload(session_id=session_id))
    finally:
        orchestrator.end_session(session_id)


async def handle_client_message(
    websocket: WebSocket,
    session_id: str,
    raw_message: str,
    sender: Any,
) -> None:
    try:
        event_type, payload = parse_client_message(raw_message)

        if event_type == ClientEventType.AUDIO_CHUNK:
            chunk = base64.b64decode(payload["data"])
            orchestrator.ingest_audio_chunk(session_id, chunk, payload["mimeType"])
            has_speech: bool = payload.get("hasSpeech", True)
            await orchestrator.check_speech_end(session_id, has_speech, sender)

        elif event_type == ClientEventType.VIDEO_FRAME:
            frame = base64.b64decode(payload["data"])
            orchestrator.attach_frame(session_id, frame, payload["mimeType"])

        elif event_type == ClientEventType.END_UTTERANCE:
            orchestrator.mark_speech_ended(session_id)
            await orchestrator.finalize_turn_when_ready(session_id, sender)

        elif event_type == ClientEventType.PING:
            await sender(pong_payload(session_id))

        elif event_type == ClientEventType.STOP:
            await websocket.close()

    except PipelineError as exc:
        turn_id = orchestrator.get_current_turn_id(session_id)
        orchestrator.record_pipeline_error(session_id, exc, turn_id)
        log = get_logger(session_id=session_id)
        log.error(
            "turn.failed",
            pipeline_step=str(exc.step),
            status="failed",
            error_code=str(exc.code),
            error=exc.message,
            details=exc.details,
        )
        await safe_send_json(websocket, exc.to_payload(session_id=session_id, turn_id=turn_id))
        await safe_send_json(websocket, status_payload(ConversationPhase.ERROR))


async def safe_send_json(websocket: WebSocket, payload: dict[str, Any]) -> None:
    try:
        await websocket.send_json(payload)
    except RuntimeError:
        log = pipeline_logger(PipelineStep.TRANSPORT)
        log.warning("transport.send_failed", status="failed")
