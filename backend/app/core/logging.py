from __future__ import annotations

import structlog

REDACTED_KEYS = frozenset({"api_key", "token", "secret", "password", "authorization", "credentials"})


def _redact_secrets(
    logger: object,
    method_name: str,
    event_dict: dict[str, object],
) -> dict[str, object]:
    for key in list(event_dict.keys()):
        if any(s in key.lower() for s in REDACTED_KEYS):
            event_dict[key] = "***"
    return event_dict


def setup_logging() -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            _redact_secrets,
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(**initial_context: object) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(**initial_context)


def pipeline_logger(
    pipeline_step: str,
    *,
    session_id: str | None = None,
    turn_id: str | None = None,
) -> structlog.stdlib.BoundLogger:
    ctx: dict[str, object] = {"pipeline_step": pipeline_step}
    if session_id:
        ctx["session_id"] = session_id
    if turn_id:
        ctx["turn_id"] = turn_id
    return structlog.get_logger(**ctx)
