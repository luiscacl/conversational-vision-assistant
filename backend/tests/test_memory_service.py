from __future__ import annotations

from app.models import ChatMessage, VisualContext, VisionResult
from app.services.memory_service import (
    build_memory_anchor,
    detect_memory_intent,
    extract_anchor_from_transcript,
    MemoryIntent,
    prepare_composition_context,
    retrieve_context,
)


def test_detect_no_memory_intent() -> None:
    assert detect_memory_intent("what do you see") == MemoryIntent.NONE
    assert detect_memory_intent("read this text") == MemoryIntent.NONE
    assert detect_memory_intent("") == MemoryIntent.NONE
    assert detect_memory_intent("describe this") == MemoryIntent.NONE
    assert detect_memory_intent("what's in the frame") == MemoryIntent.NONE


def test_detect_reference_first() -> None:
    assert detect_memory_intent("what about the first item") == MemoryIntent.REFERENCE_FIRST
    assert detect_memory_intent("go back to the first one") == MemoryIntent.REFERENCE_FIRST
    assert detect_memory_intent("the initial one") == MemoryIntent.REFERENCE_FIRST
    assert detect_memory_intent("go back to the first item") == MemoryIntent.REFERENCE_FIRST
    assert detect_memory_intent("what did you say about the first one") == MemoryIntent.REFERENCE_FIRST


def test_detect_reference_last() -> None:
    assert detect_memory_intent("what did you say about the previous item") == MemoryIntent.REFERENCE_LAST
    assert detect_memory_intent("the last one") == MemoryIntent.REFERENCE_LAST
    assert detect_memory_intent("go back to what you said") == MemoryIntent.REFERENCE_LAST
    assert detect_memory_intent("previous response") == MemoryIntent.REFERENCE_LAST
    assert detect_memory_intent("do you remember the person that I just showed you") == MemoryIntent.REFERENCE_LAST
    assert detect_memory_intent("do you remember what I just showed you") == MemoryIntent.REFERENCE_LAST
    assert detect_memory_intent("what did I show you") == MemoryIntent.REFERENCE_LAST
    assert detect_memory_intent("what did I just show you") == MemoryIntent.REFERENCE_LAST
    assert detect_memory_intent("the person I showed you") == MemoryIntent.REFERENCE_LAST
    assert detect_memory_intent("remember what I showed you") == MemoryIntent.REFERENCE_LAST


def test_detect_reference_earlier() -> None:
    assert detect_memory_intent("the earlier item") == MemoryIntent.REFERENCE_EARLIER
    assert detect_memory_intent("before that") == MemoryIntent.REFERENCE_EARLIER
    assert detect_memory_intent("what did I show you before") == MemoryIntent.REFERENCE_EARLIER
    assert detect_memory_intent("the one I saw earlier") == MemoryIntent.REFERENCE_EARLIER
    assert detect_memory_intent("how does this compare to the one I saw earlier") == MemoryIntent.COMPARE  # compare first


def test_detect_compare() -> None:
    assert detect_memory_intent("compare this with the first") == MemoryIntent.COMPARE
    assert detect_memory_intent("how does this compare") == MemoryIntent.COMPARE
    assert detect_memory_intent("comparison with previous") == MemoryIntent.COMPARE
    assert detect_memory_intent("what's the difference") == MemoryIntent.COMPARE
    assert detect_memory_intent("compare this with the previous one") == MemoryIntent.COMPARE
    assert detect_memory_intent("how does this compare to the one I saw earlier") == MemoryIntent.COMPARE


def test_detect_recall_named_entity() -> None:
    assert detect_memory_intent("this is Jorge, remember him") == MemoryIntent.RECALL_NAMED_ENTITY
    assert detect_memory_intent("this is Maria, remember her") == MemoryIntent.RECALL_NAMED_ENTITY
    assert detect_memory_intent("this is my laptop, remember it") == MemoryIntent.RECALL_NAMED_ENTITY
    assert detect_memory_intent("this is the product, remember this") == MemoryIntent.RECALL_NAMED_ENTITY
    assert detect_memory_intent("this person is Jorge") == MemoryIntent.RECALL_NAMED_ENTITY
    assert detect_memory_intent("this is my phone") == MemoryIntent.RECALL_NAMED_ENTITY
    assert detect_memory_intent("remember this person") == MemoryIntent.RECALL_NAMED_ENTITY
    assert detect_memory_intent("remember this thing") == MemoryIntent.RECALL_NAMED_ENTITY


def test_detect_recall_named_entity_vs_reference_last() -> None:
    """'do you remember him' without 'this is' should be REFERENCE_LAST."""
    assert detect_memory_intent("do you remember him") == MemoryIntent.REFERENCE_LAST
    assert detect_memory_intent("do you remember the person I showed you") == MemoryIntent.REFERENCE_LAST


def _make_messages(n_turns: int) -> list[ChatMessage]:
    msgs: list[ChatMessage] = []
    for i in range(n_turns):
        msgs.append(ChatMessage(role="user", text=f"user {i}"))
        msgs.append(ChatMessage(role="assistant", text=f"assistant {i}"))
    return msgs


def _make_visual_contexts(n: int) -> list[VisualContext]:
    return [
        VisualContext(
            labels=[f"label{i}"],
            ocr_text="",
            objects=[f"obj{i}"],
            summary=f"Summary for turn {i}",
            keywords=[f"kw{i}"],
            confidence="high",
            duration_ms=10.0,
        )
        for i in range(n)
    ]


def test_retrieve_no_history() -> None:
    assert retrieve_context(
        MemoryIntent.REFERENCE_FIRST,
        [],
        [],
        "first item",
    ) is None


def test_retrieve_recall_named_entity_returns_none() -> None:
    """RECALL_NAMED_ENTITY does not retrieve; it's for storage acknowledgment."""
    assert retrieve_context(
        MemoryIntent.RECALL_NAMED_ENTITY,
        _make_messages(1),
        _make_visual_contexts(1),
        "this is Jorge, remember him",
    ) is None


def test_retrieve_first() -> None:
    msgs = _make_messages(2)
    visuals = _make_visual_contexts(2)
    ctx = retrieve_context(MemoryIntent.REFERENCE_FIRST, msgs, visuals, "first")
    assert ctx is not None
    assert ctx.turn_index == 0
    assert ctx.user_message and ctx.user_message.text == "user 0"
    assert ctx.assistant_message and ctx.assistant_message.text == "assistant 0"
    assert ctx.visual is not None


def test_retrieve_last() -> None:
    msgs = _make_messages(2)
    visuals = _make_visual_contexts(2)
    ctx = retrieve_context(MemoryIntent.REFERENCE_LAST, msgs, visuals, "previous")
    assert ctx is not None
    assert ctx.turn_index == -1
    assert ctx.assistant_message and ctx.assistant_message.text == "assistant 1"


def test_retrieve_earlier() -> None:
    msgs = _make_messages(3)
    visuals = _make_visual_contexts(3)
    ctx = retrieve_context(MemoryIntent.REFERENCE_EARLIER, msgs, visuals, "earlier")
    assert ctx is not None
    assert ctx.turn_index == -2
    assert ctx.assistant_message and ctx.assistant_message.text == "assistant 1"


def test_retrieve_earlier_single_turn_fallback() -> None:
    msgs = _make_messages(1)
    visuals = _make_visual_contexts(1)
    ctx = retrieve_context(MemoryIntent.REFERENCE_EARLIER, msgs, visuals, "earlier")
    assert ctx is not None
    assert ctx.assistant_message and ctx.assistant_message.text == "assistant 0"


def test_retrieve_compare_with_first() -> None:
    msgs = _make_messages(2)
    visuals = _make_visual_contexts(2)
    ctx = retrieve_context(MemoryIntent.COMPARE, msgs, visuals, "compare this with the first one")
    assert ctx is not None
    assert ctx.compare_with_first is True
    assert ctx.turn_index == 0


def test_retrieve_compare_with_previous() -> None:
    msgs = _make_messages(2)
    visuals = _make_visual_contexts(2)
    ctx = retrieve_context(MemoryIntent.COMPARE, msgs, visuals, "compare this with the previous one")
    assert ctx is not None
    assert ctx.compare_with_first is False
    assert ctx.turn_index == -1


def test_retrieve_first_preserves_actual_first_turn() -> None:
    """REFERENCE_FIRST must return the actual first turn, not first of truncated window."""
    msgs = _make_messages(5)
    visuals = _make_visual_contexts(5)
    ctx = retrieve_context(MemoryIntent.REFERENCE_FIRST, msgs, visuals, "what about the first item")
    assert ctx is not None
    assert ctx.turn_index == 0
    assert ctx.turn_label == "first"
    assert ctx.user_message and ctx.user_message.text == "user 0"
    assert ctx.assistant_message and ctx.assistant_message.text == "assistant 0"
    assert ctx.visual is not None
    assert "label0" in ctx.prior_visual_summary or "Summary for turn 0" in ctx.prior_visual_summary


def test_retrieve_last_returns_previous_turn() -> None:
    """REFERENCE_LAST returns the most recent prior turn."""
    msgs = _make_messages(3)
    visuals = _make_visual_contexts(3)
    ctx = retrieve_context(MemoryIntent.REFERENCE_LAST, msgs, visuals, "what did I show you")
    assert ctx is not None
    assert ctx.turn_index == -1
    assert ctx.turn_label == "previous"
    assert ctx.assistant_message and ctx.assistant_message.text == "assistant 2"


def test_retrieve_earlier_returns_second_to_last() -> None:
    """REFERENCE_EARLIER returns the turn before the last."""
    msgs = _make_messages(3)
    visuals = _make_visual_contexts(3)
    ctx = retrieve_context(MemoryIntent.REFERENCE_EARLIER, msgs, visuals, "what did I show you before")
    assert ctx is not None
    assert ctx.turn_index == -2
    assert ctx.turn_label == "earlier"
    assert ctx.assistant_message and ctx.assistant_message.text == "assistant 1"


def test_retrieve_compare_includes_metadata() -> None:
    """COMPARE returns compare_mode metadata."""
    msgs = _make_messages(2)
    visuals = _make_visual_contexts(2)
    ctx_first = retrieve_context(MemoryIntent.COMPARE, msgs, visuals, "compare this with the first one")
    assert ctx_first is not None
    assert ctx_first.compare_with_first is True
    assert ctx_first.compare_mode.get("compare_with_first") is True

    ctx_prev = retrieve_context(MemoryIntent.COMPARE, msgs, visuals, "compare with the previous one")
    assert ctx_prev is not None
    assert ctx_prev.compare_with_first is False
    assert ctx_prev.compare_mode.get("compare_with_first") is False


def test_retrieve_named_anchor_when_provided() -> None:
    """Named anchors allow lookup by name (e.g. 'Jorge')."""
    anchor = VisualContext(
        labels=["person", "male"],
        ocr_text="",
        objects=["face"],
        summary="A person named Jorge",
        keywords=["jorge", "person"],
        confidence="high",
        duration_ms=0,
    )
    named_anchors = {"Jorge": anchor}
    msgs = _make_messages(1)
    visuals = _make_visual_contexts(1)
    ctx = retrieve_context(
        MemoryIntent.REFERENCE_LAST,
        msgs,
        visuals,
        "do you remember Jorge",
        named_anchors=named_anchors,
    )
    assert ctx is not None
    assert ctx.turn_label == "named"
    assert ctx.visual is anchor
    assert "Jorge" in ctx.prior_visual_summary or "person" in ctx.prior_visual_summary


def test_extract_anchor_this_is_my_phone() -> None:
    """Extract anchor from 'this is my phone'."""
    visual = VisualContext(
        labels=["phone", "device"],
        ocr_text="",
        objects=["smartphone"],
        summary="A smartphone",
        keywords=["phone", "device"],
        confidence="high",
        duration_ms=0,
    )
    result = extract_anchor_from_transcript("this is my phone", visual)
    assert result is not None
    alias, entity_type = result
    assert "phone" in alias.lower()
    assert entity_type == "phone"


def test_extract_anchor_this_person_is_jorge() -> None:
    """Extract anchor from 'this person is Jorge'."""
    visual = VisionResult(labels=["person"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0)
    result = extract_anchor_from_transcript("this person is Jorge", visual)
    assert result is not None
    alias, entity_type = result
    assert alias.lower() == "jorge"
    assert entity_type == "person"


def test_build_memory_anchor_creates_anchor() -> None:
    """build_memory_anchor produces valid MemoryAnchor."""
    visual = VisionResult(labels=["person", "male"], ocr_text="", objects=["face"], label_count=2, object_count=1, duration_ms=0)
    anchor = build_memory_anchor("this is Jorge, remember him", visual, turn_id="t1")
    assert anchor is not None
    assert anchor.alias.lower() == "jorge"
    assert anchor.entity_type == "person"
    assert anchor.visual is not None
    assert "person" in anchor.summary.lower() or "face" in anchor.summary.lower()


def test_retrieve_named_anchor_ignored_when_empty() -> None:
    """Without named_anchors, normal retrieval applies."""
    msgs = _make_messages(1)
    visuals = _make_visual_contexts(1)
    ctx = retrieve_context(
        MemoryIntent.REFERENCE_LAST,
        msgs,
        visuals,
        "do you remember the person",
        named_anchors=None,
    )
    assert ctx is not None
    assert ctx.turn_label == "previous"
    assert ctx.visual is not None


def test_detect_expanded_memory_phrases() -> None:
    """New phrases for better follow-up detection."""
    assert detect_memory_intent("and that") == MemoryIntent.REFERENCE_LAST
    assert detect_memory_intent("what about that") == MemoryIntent.REFERENCE_LAST
    assert detect_memory_intent("the previous image") == MemoryIntent.REFERENCE_LAST
    assert detect_memory_intent("what was in the first image") == MemoryIntent.REFERENCE_FIRST
    assert detect_memory_intent("tell me about the previous one") == MemoryIntent.REFERENCE_LAST


def test_prepare_composition_context_current_only() -> None:
    """NONE intent -> current_only mode, memory_used=False."""
    ctx = prepare_composition_context(
        "what do you see",
        [],
        [],
        VisionResult(labels=["laptop"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0),
    )
    assert ctx.mode == "current_only"
    assert ctx.memory_used is False
    assert ctx.anchor_to_store is None
    assert "laptop" in ctx.current_visual_summary


def test_prepare_composition_context_recall_named_entity() -> None:
    """RECALL_NAMED_ENTITY -> recall_named_entity mode, anchor_to_store set."""
    visual = VisionResult(labels=["person"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0)
    ctx = prepare_composition_context("this person is Jorge", [], [], visual)
    assert ctx.mode == "recall_named_entity"
    assert ctx.memory_used is True
    assert ctx.anchor_to_store is not None
    assert ctx.anchor_to_store.alias.lower() == "jorge"
    assert "remember" in ctx.fallback_text.lower() or "showing" in ctx.fallback_text.lower()


def test_prepare_composition_context_insufficient_history() -> None:
    """Memory intent but no history -> insufficient_history, fallback_text."""
    ctx = prepare_composition_context(
        "what about the first item",
        [],
        [],
        VisionResult(labels=["x"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0),
    )
    assert ctx.mode == "insufficient_history"
    assert ctx.memory_used is True
    assert ctx.anchor_to_store is None
    assert "don't have enough" in ctx.fallback_text or "history" in ctx.fallback_text.lower()


def test_prepare_composition_context_memory_reference() -> None:
    """REFERENCE_LAST with history -> memory_reference mode."""
    msgs = _make_messages(2)
    visuals = _make_visual_contexts(2)
    ctx = prepare_composition_context(
        "what did I show you",
        msgs,
        visuals,
        VisionResult(labels=["new"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0),
    )
    assert ctx.mode == "memory_reference"
    assert ctx.memory_used is True
    assert ctx.turn_label == "previous"
    assert ctx.prior_visual_summary 


def test_prepare_composition_context_compare() -> None:
    """COMPARE with history -> compare mode, prior + current."""
    msgs = _make_messages(2)
    visuals = _make_visual_contexts(2)
    ctx = prepare_composition_context(
        "compare this with the previous one",
        msgs,
        visuals,
        VisionResult(labels=["current"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0),
    )
    assert ctx.mode == "compare"
    assert ctx.memory_used is True
    assert ctx.prior_visual_summary
    assert "current" in ctx.current_visual_summary


def test_prepare_composition_context_named_anchor_lookup() -> None:
    """Named anchor in transcript -> memory_reference with anchor visual."""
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
    ctx = prepare_composition_context(
        "do you remember Jorge",
        [],
        [],
        VisionResult(labels=["other"], ocr_text="", objects=[], label_count=1, object_count=0, duration_ms=0),
        named_anchors=named_anchors,
    )
    assert ctx.mode == "memory_reference"
    assert ctx.memory_used is True
    assert "Jorge" in ctx.named_anchors_summary or "jorge" in ctx.named_anchors_summary
