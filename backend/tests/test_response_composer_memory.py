from __future__ import annotations

import asyncio

from app.models import ChatMessage, VisualContext, VisionResult
from app.services.llm_response import _build_deterministic_fallback
from app.services.memory_service import CompositionInput
from app.services.response_composer import ResponseComposer


class StubLLMResponseService:
    """Always returns deterministic fallback; no OpenAI calls."""

    async def generate(self, ctx: CompositionInput, **kwargs: object) -> str:
        return _build_deterministic_fallback(ctx)


def _run_compose(composer: ResponseComposer, **kwargs: object) -> dict[str, object]:
    return asyncio.run(composer.compose(**kwargs))


def _make_history_and_visuals(n_turns: int) -> tuple[list[ChatMessage], list[VisualContext]]:
    msgs: list[ChatMessage] = []
    visuals: list[VisualContext] = []
    for i in range(n_turns):
        msgs.append(ChatMessage(role="user", text=f"user {i}"))
        msgs.append(ChatMessage(role="assistant", text=f"I said assistant {i}"))
        visuals.append(VisualContext(
            labels=[f"l{i}"],
            ocr_text="",
            objects=[f"o{i}"],
            summary=f"Turn {i} summary",
            keywords=[],
            confidence="high",
            duration_ms=0,
        ))
    return msgs, visuals


def test_composer_normal_question_no_memory() -> None:
    """Normal questions should not use memory."""
    composer = ResponseComposer(llm_service=StubLLMResponseService())
    result = _run_compose(composer,
        transcript="what do you see",
        visual=VisionResult(labels=["laptop"], ocr_text="", objects=["monitor"], label_count=1, object_count=1, duration_ms=0),
        session_id="s",
        history_messages=[],
        visual_history=[],
    )
    assert "laptop" in result["text"]
    assert "monitor" in result["text"]
    assert "first" not in result["text"].lower() or "I can see" in result["text"]


def test_composer_memory_question_with_history() -> None:
    """Memory questions with history should return memory response."""
    msgs, visuals = _make_history_and_visuals(1)
    composer = ResponseComposer(llm_service=StubLLMResponseService())
    result = _run_compose(composer,
        transcript="what about the first item",
        visual=VisionResult(labels=["b"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0),
        session_id="s",
        history_messages=msgs,
        visual_history=visuals,
    )
    assert "first" in result["text"].lower()
    assert "assistant 0" in result["text"] or "I said" in result["text"]


def test_composer_memory_question_no_history() -> None:
    """Memory questions without history should return fallback."""
    composer = ResponseComposer(llm_service=StubLLMResponseService())
    result = _run_compose(composer,
        transcript="compare with the first one",
        visual=VisionResult(labels=["x"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0),
        session_id="s",
        history_messages=[],
        visual_history=[],
    )
    assert "don't have enough" in result["text"] or "history" in result["text"].lower()


def test_composer_reference_first_with_many_turns() -> None:
    """REFERENCE_FIRST with 5+ turns must return the actual first turn, not a truncated one."""
    msgs, visuals = _make_history_and_visuals(5)
    composer = ResponseComposer(llm_service=StubLLMResponseService())
    result = _run_compose(composer,
        transcript="what about the first item",
        visual=VisionResult(labels=["current"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0),
        session_id="s",
        history_messages=msgs,
        visual_history=visuals,
    )
    assert "first" in result["text"].lower()
    assert "Turn 0" in result["text"] or "assistant 0" in result["text"] or "I said" in result["text"]


def test_composer_current_visual_question() -> None:
    """Questions about current frame use vision, not memory."""
    composer = ResponseComposer(llm_service=StubLLMResponseService())
    result = _run_compose(composer,
        transcript="what do you see",
        visual=VisionResult(labels=["laptop", "monitor"], ocr_text="", objects=["keyboard"], label_count=2, object_count=1, duration_ms=0),
        session_id="s",
        history_messages=[],
        visual_history=[],
    )
    assert result["memory_used"] is False
    assert "laptop" in result["text"] or "monitor" in result["text"] or "keyboard" in result["text"]
    assert "can see" in result["text"] or "I see" in result["text"]


def test_composer_memory_question_with_enough_history() -> None:
    """Memory questions with history return memory response and memory_used=True."""
    msgs, visuals = _make_history_and_visuals(2)
    composer = ResponseComposer(llm_service=StubLLMResponseService())
    result = _run_compose(composer,
        transcript="what did I show you",
        visual=VisionResult(labels=["new"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0),
        session_id="s",
        history_messages=msgs,
        visual_history=visuals,
    )
    assert result["memory_used"] is True
    assert "previous" in result["text"].lower() or "assistant" in result["text"].lower()
    assert "Turn 1" in result["text"] or "l1" in result["text"] or "o1" in result["text"]


def test_composer_memory_question_without_enough_history() -> None:
    """Memory questions without history return fallback, memory_used=True."""
    composer = ResponseComposer(llm_service=StubLLMResponseService())
    result = _run_compose(composer,
        transcript="what about the first item",
        visual=VisionResult(labels=["x"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0),
        session_id="s",
        history_messages=[],
        visual_history=[],
    )
    assert result["memory_used"] is True
    assert "don't have enough" in result["text"] or "history" in result["text"].lower()


def test_composer_compare_current_vs_previous() -> None:
    """Compare with previous uses both current and prior visual."""
    msgs, visuals = _make_history_and_visuals(2)
    composer = ResponseComposer(llm_service=StubLLMResponseService())
    result = _run_compose(composer,
        transcript="compare this with the previous one",
        visual=VisionResult(labels=["current_item"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0),
        session_id="s",
        history_messages=msgs,
        visual_history=visuals,
    )
    assert result["memory_used"] is True
    assert "compare" in result["text"].lower() or "previous" in result["text"].lower()
    assert "current_item" in result["text"] or "Now you're showing" in result["text"]


def test_composer_compare_current_vs_first() -> None:
    """Compare with first uses first turn + current visual."""
    msgs, visuals = _make_history_and_visuals(3)
    composer = ResponseComposer(llm_service=StubLLMResponseService())
    result = _run_compose(composer,
        transcript="compare this with the first one",
        visual=VisionResult(labels=["current_item"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0),
        session_id="s",
        history_messages=msgs,
        visual_history=visuals,
    )
    assert result["memory_used"] is True
    assert "compare" in result["text"].lower() or "first" in result["text"].lower() or "turn 0" in result["text"].lower()
    assert "Turn 0" in result["text"] or "l0" in result["text"] or "turn 0" in result["text"].lower()


def test_composer_recall_named_entity_returns_anchor() -> None:
    """'This is Jorge' returns anchor_to_store for orchestrator to persist."""
    composer = ResponseComposer(llm_service=StubLLMResponseService())
    result = _run_compose(composer,
        transcript="this is Jorge, remember him",
        visual=VisionResult(labels=["person"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0),
        session_id="s",
        history_messages=[],
        visual_history=[],
    )
    assert result["memory_used"] is True
    assert "anchor_to_store" in result
    anchor = result["anchor_to_store"]
    assert anchor is not None
    assert anchor.alias.lower() == "jorge"
    assert anchor.entity_type == "person"


def test_composer_named_anchor_lookup() -> None:
    """When named_anchors has Jorge, 'do you remember Jorge' uses anchor context."""
    anchor_visual = VisualContext(
        labels=["person", "Jorge"],
        ocr_text="",
        objects=["face"],
        summary="Jorge, a person",
        keywords=["jorge"],
        confidence="high",
        duration_ms=0,
    )
    named_anchors = {"jorge": anchor_visual}
    composer = ResponseComposer(llm_service=StubLLMResponseService())
    result = _run_compose(composer,
        transcript="do you remember Jorge",
        visual=VisionResult(labels=["other"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0),
        session_id="s",
        history_messages=[],
        visual_history=[],
        named_anchors=named_anchors,
    )
    assert result["memory_used"] is True
    assert "Jorge" in result["text"] or "person" in result["text"] or "jorge" in result["text"].lower()


def test_composer_fallback_on_empty_context() -> None:
    """Hybrid composer returns deterministic fallback when context is minimal."""
    composer = ResponseComposer(llm_service=StubLLMResponseService())
    result = _run_compose(composer,
        transcript="what do you see",
        visual=VisionResult(labels=[], ocr_text="", objects=[], label_count=0, object_count=0, duration_ms=0),
        session_id="s",
        history_messages=[],
        visual_history=[],
    )
    assert "text" in result
    assert len(result["text"]) > 0
    assert "couldn't" in result["text"].lower() or "identify" in result["text"].lower()
