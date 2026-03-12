from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.models import ChatMessage, TurnStatus
from app.persistence.facade import PersistenceFacade
from app.persistence.repositories import ConversationRepository


def test_facade_on_session_start_swallows_errors() -> None:
    """on_session_start does not raise when repo fails."""
    repo = MagicMock(spec=ConversationRepository)
    repo.create_session_record.side_effect = RuntimeError("DB down")

    facade = PersistenceFacade(repo)
    facade.on_session_start("sess-x", turn_counter=0)

    repo.create_session_record.assert_called_once_with("sess-x", 0)


def test_facade_on_turn_start_swallows_errors() -> None:
    """on_turn_start does not raise when repo fails."""
    repo = MagicMock(spec=ConversationRepository)
    repo.create_turn_record.side_effect = RuntimeError("DB down")

    facade = PersistenceFacade(repo)
    facade.on_turn_start("sess-x", "turn-x", status=TurnStatus.COLLECTING)

    repo.create_turn_record.assert_called_once()


def test_facade_on_user_message_swallows_errors() -> None:
    """on_user_message does not raise when repo fails."""
    repo = MagicMock(spec=ConversationRepository)
    repo.save_message.side_effect = RuntimeError("DB down")

    facade = PersistenceFacade(repo)
    msg = ChatMessage(role="user", text="hello")
    facade.on_user_message("sess-x", "turn-x", msg)

    repo.save_message.assert_called_once()


def test_facade_on_pipeline_error_swallows_errors() -> None:
    """on_pipeline_error does not raise when repo fails."""
    repo = MagicMock(spec=ConversationRepository)
    repo.save_pipeline_error.side_effect = RuntimeError("DB down")

    facade = PersistenceFacade(repo)
    facade.on_pipeline_error(
        "sess-x", "transcription", "timeout", "Timed out",
        retryable=True, turn_id="turn-x",
    )


def test_facade_happy_path_persists(session_factory) -> None:
    """Facade with real repo persists without error."""
    repo = ConversationRepository(session_factory)
    facade = PersistenceFacade(repo)

    facade.on_session_start("sess-ok", turn_counter=0)
    facade.on_turn_start("sess-ok", "turn-ok", TurnStatus.COLLECTING)
    facade.on_user_message("sess-ok", "turn-ok", ChatMessage(role="user", text="hi"))
    facade.on_assistant_message("sess-ok", "turn-ok", ChatMessage(role="assistant", text="hello"))
    facade.on_turn_completed(
        "sess-ok", "turn-ok",
        transcript="hi", response_text="hello",
        transcription_duration_ms=100.0, vision_duration_ms=200.0, total_duration_ms=300.0,
    )

    with session_factory() as db:
        from app.persistence.models import DBSession, DBMessage, DBTurn

        sess = db.query(DBSession).filter(DBSession.session_id == "sess-ok").first()
        assert sess is not None

        msgs = db.query(DBMessage).filter(DBMessage.session_id == "sess-ok").all()
        assert len(msgs) == 2

        turn = db.query(DBTurn).filter(DBTurn.turn_id == "turn-ok").first()
        assert turn is not None
        assert turn.status == "completed"
