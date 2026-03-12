from __future__ import annotations

from app.models import ChatMessage, SessionState, TurnStatus, VisionResult
from app.models import VisualContext
from app.persistence.repositories import ConversationRepository


def test_create_session_record(session_factory) -> None:
    """Session record is created and can be found."""
    repo = ConversationRepository(session_factory)
    repo.create_session_record("sess-001", turn_counter=0)

    with session_factory() as db:
        from app.persistence.models import DBSession

        row = db.query(DBSession).filter(DBSession.session_id == "sess-001").first()
        assert row is not None
        assert row.turn_counter == 0


def test_save_session_with_messages(session_factory) -> None:
    """Session and messages persist correctly."""
    repo = ConversationRepository(session_factory)
    state = SessionState(session_id="sess-002", turn_counter=1)
    state.add_message(ChatMessage(role="user", text="hello"))
    state.add_message(ChatMessage(role="assistant", text="hi there"))

    repo.save_session(state)

    with session_factory() as db:
        from app.persistence.models import DBSession, DBMessage

        sess = db.query(DBSession).filter(DBSession.session_id == "sess-002").first()
        assert sess is not None
        assert sess.turn_counter == 1

        msgs = db.query(DBMessage).filter(DBMessage.session_id == "sess-002").all()
        assert len(msgs) == 2
        roles = {m.role for m in msgs}
        assert "user" in roles
        assert "assistant" in roles


def test_create_turn_record(session_factory) -> None:
    """Turn record is created with correct status."""
    repo = ConversationRepository(session_factory)
    repo.create_session_record("sess-003", turn_counter=0)
    repo.create_turn_record("sess-003", "turn-001", TurnStatus.COLLECTING)

    with session_factory() as db:
        from app.persistence.models import DBTurn

        turn = db.query(DBTurn).filter(DBTurn.turn_id == "turn-001").first()
        assert turn is not None
        assert turn.session_id == "sess-003"
        assert turn.status == "collecting"


def test_update_turn_completed(session_factory) -> None:
    """Turn can be updated to completed with metrics."""
    repo = ConversationRepository(session_factory)
    repo.create_session_record("sess-004", turn_counter=0)
    repo.create_turn_record("sess-004", "turn-002", TurnStatus.COLLECTING)
    repo.update_turn_completed(
        "sess-004",
        "turn-002",
        transcript="what do you see",
        response_text="I see a laptop",
        transcription_duration_ms=450.0,
        vision_duration_ms=890.0,
        total_duration_ms=1350.0,
    )

    with session_factory() as db:
        from app.persistence.models import DBTurn

        turn = db.query(DBTurn).filter(DBTurn.turn_id == "turn-002").first()
        assert turn is not None
        assert turn.status == "completed"
        assert turn.transcript == "what do you see"
        assert turn.response_text == "I see a laptop"
        assert turn.transcription_duration_ms == 450.0
        assert turn.vision_duration_ms == 890.0
        assert turn.total_duration_ms == 1350.0


def test_update_turn_failed(session_factory) -> None:
    """Turn can be updated to failed."""
    repo = ConversationRepository(session_factory)
    repo.create_session_record("sess-005", turn_counter=0)
    repo.create_turn_record("sess-005", "turn-003", TurnStatus.COLLECTING)
    repo.update_turn_failed("sess-005", "turn-003")

    with session_factory() as db:
        from app.persistence.models import DBTurn

        turn = db.query(DBTurn).filter(DBTurn.turn_id == "turn-003").first()
        assert turn is not None
        assert turn.status == "failed"


def test_save_visual_context_from_visual_context(session_factory) -> None:
    """VisualContext persists with all enriched fields."""
    repo = ConversationRepository(session_factory)
    repo.create_session_record("sess-006", turn_counter=0)
    repo.create_turn_record("sess-006", "turn-004", TurnStatus.COMPLETED)

    visual = VisualContext(
        labels=["laptop", "monitor"],
        ocr_text="Hello",
        objects=["device"],
        summary="A laptop and monitor",
        keywords=["laptop", "monitor"],
        confidence="high",
        duration_ms=120.0,
    )
    repo.save_visual_context("turn-004", visual)

    with session_factory() as db:
        from app.persistence.models import DBVisualContext

        vc = db.query(DBVisualContext).filter(DBVisualContext.turn_id == "turn-004").first()
        assert vc is not None
        assert "laptop" in vc.labels_json
        assert vc.ocr_text == "Hello"
        assert vc.summary == "A laptop and monitor"
        assert vc.confidence == "high"
        assert vc.duration_ms == 120.0


def test_save_visual_context_from_vision_result(session_factory) -> None:
    """VisionResult (raw) persists with minimal fields."""
    repo = ConversationRepository(session_factory)
    repo.create_session_record("sess-007", turn_counter=0)
    repo.create_turn_record("sess-007", "turn-005", TurnStatus.COMPLETED)

    vision = VisionResult(
        labels=["x"],
        ocr_text="",
        objects=[],
        label_count=1,
        object_count=0,
        duration_ms=50.0,
    )
    repo.save_visual_context("turn-005", vision)

    with session_factory() as db:
        from app.persistence.models import DBVisualContext

        vc = db.query(DBVisualContext).filter(DBVisualContext.turn_id == "turn-005").first()
        assert vc is not None
        assert vc.confidence == "empty"
        assert vc.duration_ms == 50.0


def test_save_pipeline_error(session_factory) -> None:
    """Pipeline error persists."""
    repo = ConversationRepository(session_factory)
    repo.create_session_record("sess-008", 0)
    repo.save_pipeline_error(
        "sess-008",
        step="transcription",
        code="transcription_timeout",
        message="Timed out",
        retryable=True,
        turn_id="turn-006",
    )

    with session_factory() as db:
        from app.persistence.models import DBPipelineError

        err = db.query(DBPipelineError).filter(DBPipelineError.session_id == "sess-008").first()
        assert err is not None
        assert err.step == "transcription"
        assert err.code == "transcription_timeout"
        assert err.message == "Timed out"
        assert err.retryable is True
        assert err.turn_id == "turn-006"


def test_save_pipeline_event(session_factory) -> None:
    """Pipeline event persists."""
    repo = ConversationRepository(session_factory)
    repo.create_session_record("sess-009", 0)
    repo.save_pipeline_event(
        "sess-009",
        step="transcription",
        event="transcription.completed",
        status="succeeded",
        turn_id="turn-007",
    )

    with session_factory() as db:
        from app.persistence.models import DBPipelineEvent

        ev = db.query(DBPipelineEvent).filter(DBPipelineEvent.session_id == "sess-009").first()
        assert ev is not None
        assert ev.step == "transcription"
        assert ev.event == "transcription.completed"
        assert ev.status == "succeeded"
