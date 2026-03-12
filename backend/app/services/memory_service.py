from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from ..models import ChatMessage, MemoryAnchor, VisualContext, VisionResult
from .visual_context_builder import build_visual_context

MAX_RETRIEVAL_TURNS = 20


@dataclass(slots=True)
class CompositionInput:
    """
    Structured context for hybrid response composition.
    Used by ResponseComposer to build OpenAI prompt or deterministic fallback.
    """
    mode: str
    memory_used: bool
    anchor_to_store: MemoryAnchor | None
    user_transcript: str
    current_visual_summary: str
    current_labels: list[str]
    current_objects: list[str]
    current_ocr_text: str
    prior_visual_summary: str = ""
    prior_response: str = ""
    turn_label: str = ""
    named_anchors_summary: str = ""
    fallback_text: str = ""


class MemoryIntent(StrEnum):
    NONE = "none"
    REFERENCE_FIRST = "reference_first"
    REFERENCE_LAST = "reference_last"
    REFERENCE_EARLIER = "reference_earlier"
    COMPARE = "compare"
    RECALL_NAMED_ENTITY = "recall_named_entity"


FIRST_PHRASES_FULL = [
    "first item", "first one", "the first item", "the first one",
    "go back to the first", "what did you say about the first",
    "the initial one", "from the beginning",
    "first image", "first picture", "first thing", "the first image",
    "what was in the first", "describe the first",
]
LAST_PHRASES_FULL = [
    "previous item", "previous one", "last item", "last one",
    "the previous item", "the previous one", "the last one",
    "what you said", "go back to what", "what did you say about",
    "the person i showed you", "the thing i showed you",
    "what did i show you", "what i showed you", "what i just showed you",
    "what did i just show you", "what i just show you",
    "do you remember", "you remember", "can you remember",
    "remember the person", "remember the thing", "remember what",
    "remember what i showed", "remember what i just showed",
    "and that", "what about that", "what about it", "the one before",
    "that one", "the previous image", "the last image",
    "what was in the previous", "what was in the last",
    "tell me about the previous", "tell me about the last",
]
EARLIER_PHRASES_FULL = [
    "earlier item", "before that", "the earlier one",
    "the one i saw earlier", "what i showed you before",
    "what did i show you before",
]
CURRENT_FRAME_PHRASES = [
    "what do you see", "what can you see", "describe this", "what's this",
    "what's in this image", "what's in the frame", "what's in front of you",
    "what do you see now", "what can you see now", "read this",
]
COMPARE_PHRASES_FULL = [
    "compare this with", "compare this to", "compare to",
    "compare with the previous", "compare with the first",
    "how does this compare", "how does this compare to",
    "comparison with previous", "comparison with the first",
    "compared to the previous", "compared to the first",
    "compared with the one i saw earlier",
]
ANCHOR_PATTERNS = (
    "this is ",
    "this person is ",
    "this thing is ",
    "this is my ",
)
ANCHOR_TRIGGERS = ("remember him", "remember her", "remember them", "remember this", "remember it")
REMEMBER_THIS_PATTERNS = ("remember this person", "remember this thing", "remember this")
ENTITY_TYPE_MAP = {
    "person": "person", "man": "person", "woman": "person", "people": "person",
    "phone": "phone", "mobile": "phone", "smartphone": "phone",
    "document": "document", "paper": "document", "text": "document",
    "laptop": "object", "computer": "object", "device": "object",
}

FIRST_WORDS = {"first", "initial", "beginning"}
LAST_WORDS = {"last", "previous", "latest", "recent", "recall", "remember", "remembered"}
EARLIER_WORDS = {"earlier", "before", "prior"}
COMPARE_WORDS = {"compare", "comparison", "compared", "versus", "vs", "difference", "different"}

COMPARE_FIRST_INDICATORS = ("first", "initial", "beginning", "the first one", "first one")
COMPARE_PREVIOUS_INDICATORS = ("previous", "last", "earlier", "before", "prior", "the one i saw")


@dataclass(slots=True)
class RetrievedContext:
    """
    Context retrieved for a memory reference.
    Provides prior turn data and metadata for the composer.
    """
    intent: MemoryIntent
    turn_index: int | None
    compare_with_first: bool 
    user_message: ChatMessage | None
    assistant_message: ChatMessage | None
    visual: VisualContext | VisionResult | None
    prior_visual_summary: str = ""
    turn_label: str = ""
    compare_mode: dict[str, Any] = field(default_factory=dict)


def _normalize(transcript: str) -> str:
    return re.sub(r"\s+", " ", transcript.lower().strip())


def extract_anchor_from_transcript(
    transcript: str,
    visual: VisualContext | VisionResult,
) -> tuple[str, str] | None:
    """
    Extract (alias, entity_type) from transcript when user introduces a label.
    """
    t = _normalize(transcript)
    if not t:
        return None

    alias: str | None = None
    entity_type = "object"

    for prefix in ANCHOR_PATTERNS:
        if prefix in t:
            rest = t.split(prefix, 1)[-1].strip()
            for sep in (",", ".", " remember", " and"):
                if sep in rest:
                    rest = rest.split(sep)[0].strip()
            if rest and len(rest) >= 2:
                alias = rest
                break

    if alias is None and any(p in t for p in REMEMBER_THIS_PATTERNS):
        if "person" in t:
            entity_type = "person"
            alias = "the person" if not (hasattr(visual, "labels") and visual.labels) else visual.labels[0]
        elif "thing" in t:
            entity_type = "object"
            alias = "the thing" if not (hasattr(visual, "objects") and visual.objects) else visual.objects[0]
        else:
            alias = "this"
        if isinstance(alias, list):
            alias = alias[0] if alias else "this"

    if alias is None:
        return None

    for kw, et in ENTITY_TYPE_MAP.items():
        if kw in t:
            entity_type = et
            break
    if "him" in t or "her" in t:
        entity_type = "person"

    return (alias.strip(), entity_type)


def build_memory_anchor(
    transcript: str,
    visual: VisualContext | VisionResult,
    turn_id: str | None = None,
) -> MemoryAnchor | None:
    """
    Build a MemoryAnchor from transcript + visual when user introduces a label.
    Returns None if no anchor can be extracted.
    """
    extracted = extract_anchor_from_transcript(transcript, visual)
    if not extracted:
        return None

    alias, entity_type = extracted
    summary = _visual_summary(visual)
    if isinstance(visual, VisualContext):
        keywords = list(visual.keywords)[:15]
        visual_ctx = visual
    else:
        keywords = list(visual.labels or [])[:5] + list(visual.objects or [])[:3]
        keywords = list(dict.fromkeys(kw.lower() for kw in keywords if kw))[:15]
        visual_ctx = build_visual_context(visual)
    return MemoryAnchor(
        alias=alias,
        entity_type=entity_type,
        summary=summary,
        keywords=keywords,
        turn_id=turn_id,
        visual=visual_ctx,
    )


def detect_memory_intent(transcript: str) -> MemoryIntent:
    """
    Detect if the transcript references previous conversation.
    Returns NONE if no memory reference detected.
    Order matters - check specific phrases before single words.
    """
    t = _normalize(transcript)
    if not t:
        return MemoryIntent.NONE

    words = set(t.split())

    if any(p in t for p in REMEMBER_THIS_PATTERNS):
        return MemoryIntent.RECALL_NAMED_ENTITY
    if any(p in t for p in ANCHOR_PATTERNS):
        if any(trig in t for trig in ANCHOR_TRIGGERS):
            return MemoryIntent.RECALL_NAMED_ENTITY
        if "this person is " in t or "this is my " in t or "this thing is " in t:
            return MemoryIntent.RECALL_NAMED_ENTITY

    if any(p in t for p in COMPARE_PHRASES_FULL):
        return MemoryIntent.COMPARE
    if "versus" in t or " vs " in t:
        return MemoryIntent.COMPARE
    if "difference" in t or "different" in t:
        return MemoryIntent.COMPARE

    if any(p in t for p in FIRST_PHRASES_FULL):
        return MemoryIntent.REFERENCE_FIRST
    if words & FIRST_WORDS:
        return MemoryIntent.REFERENCE_FIRST

    if any(p in t for p in EARLIER_PHRASES_FULL):
        return MemoryIntent.REFERENCE_EARLIER
    if words & EARLIER_WORDS:
        return MemoryIntent.REFERENCE_EARLIER

    if any(p in t for p in LAST_PHRASES_FULL):
        return MemoryIntent.REFERENCE_LAST
    if words & LAST_WORDS:
        return MemoryIntent.REFERENCE_LAST

    if words & COMPARE_WORDS:
        return MemoryIntent.COMPARE

    return MemoryIntent.NONE


def _prepare_retrieval_window(
    history_messages: list[ChatMessage],
    visual_history: list[VisualContext | VisionResult],
    intent: MemoryIntent,
) -> tuple[list[ChatMessage], list[VisualContext | VisionResult]]:
    """
    Prepare aligned history for retrieval.
    """
    turn_count = len(visual_history)
    if turn_count == 0:
        return [], []

    max_turns = min(MAX_RETRIEVAL_TURNS, turn_count)
    msg_per_turn = 2

    if intent == MemoryIntent.REFERENCE_FIRST and turn_count > max_turns:
        first_visual = visual_history[0:1]
        rest_visual = visual_history[-(max_turns - 1):]
        visual = first_visual + rest_visual
        first_msgs = history_messages[0:msg_per_turn]
        rest_msgs = history_messages[-(max_turns - 1) * msg_per_turn:]
        msgs = first_msgs + rest_msgs
        return msgs, visual

    if turn_count > max_turns:
        visual = visual_history[-max_turns:]
        msgs = history_messages[-max_turns * msg_per_turn:]
        return msgs, visual

    return history_messages, visual_history


def retrieve_context(
    intent: MemoryIntent,
    history_messages: list[ChatMessage],
    visual_history: list[VisualContext | VisionResult],
    transcript: str,
    *,
    named_anchors: dict[str, VisualContext | VisionResult] | None = None,
) -> RetrievedContext | None:
    """
    Retrieve context for the given intent.
    Returns None if insufficient history.
    """
    if intent == MemoryIntent.RECALL_NAMED_ENTITY:
        return None

    def _make_context(
        intent: MemoryIntent,
        turn_idx: int,
        compare_with_first: bool,
        user: ChatMessage | None,
        assistant: ChatMessage | None,
        visual: VisualContext | VisionResult | None,
        turn_label: str,
    ) -> RetrievedContext:
        prior_summary = _visual_summary(visual)
        compare_mode = {"compare_with_first": compare_with_first, "referenced_turn": turn_idx}
        return RetrievedContext(
            intent=intent,
            turn_index=turn_idx,
            compare_with_first=compare_with_first,
            user_message=user,
            assistant_message=assistant,
            visual=visual,
            prior_visual_summary=prior_summary,
            turn_label=turn_label,
            compare_mode=compare_mode,
        )

    if named_anchors:
        t_lower = transcript.lower()
        for name, anchor_visual in named_anchors.items():
            if name.lower() in t_lower:
                return _make_context(
                    intent=MemoryIntent.REFERENCE_LAST,
                    turn_idx=-1,
                    compare_with_first=False,
                    user=None,
                    assistant=None,
                    visual=anchor_visual,
                    turn_label="named",
                )

    msgs, visuals = _prepare_retrieval_window(history_messages, visual_history, intent)
    turn_count = len(visuals)
    if turn_count == 0:
        return None

    def _get_turn_messages(idx: int) -> tuple[ChatMessage | None, ChatMessage | None]:
        i = idx * 2
        if i + 1 < len(msgs):
            u, a = msgs[i], msgs[i + 1]
            if u.role == "user" and a.role == "assistant":
                return u, a
        return None, None

    if intent == MemoryIntent.REFERENCE_FIRST:
        user, assistant = _get_turn_messages(0)
        return _make_context(
            intent=intent,
            turn_idx=0,
            compare_with_first=False,
            user=user,
            assistant=assistant,
            visual=visuals[0] if visuals else None,
            turn_label="first",
        )

    if intent == MemoryIntent.REFERENCE_LAST or intent == MemoryIntent.REFERENCE_EARLIER:
        idx = -1 if intent == MemoryIntent.REFERENCE_LAST else -2
        if abs(idx) > turn_count:
            idx = -turn_count
        turn_idx = max(0, turn_count + idx)
        user, assistant = _get_turn_messages(turn_idx)
        label = "previous" if intent == MemoryIntent.REFERENCE_LAST else "earlier"
        return _make_context(
            intent=intent,
            turn_idx=idx,
            compare_with_first=False,
            user=user,
            assistant=assistant,
            visual=visuals[idx] if visuals else None,
            turn_label=label,
        )

    if intent == MemoryIntent.COMPARE:
        t_lower = transcript.lower()
        use_first = any(p in t_lower for p in COMPARE_FIRST_INDICATORS)
        use_previous = any(p in t_lower for p in COMPARE_PREVIOUS_INDICATORS)
        idx = 0 if (use_first and not use_previous and turn_count > 0) else -1
        if abs(idx) >= turn_count:
            idx = 0
        turn_idx = turn_count + idx if idx < 0 else idx
        user, assistant = _get_turn_messages(turn_idx)
        return _make_context(
            intent=intent,
            turn_idx=idx,
            compare_with_first=use_first and not use_previous,
            user=user,
            assistant=assistant,
            visual=visuals[idx] if visuals else None,
            turn_label="compare",
        )

    return None


def _visual_summary(v: VisualContext | VisionResult | None) -> str:
    if v is None:
        return "nothing specific"
    if hasattr(v, "summary") and v.summary:
        return v.summary
    parts = []
    if hasattr(v, "labels") and v.labels:
        parts.append(", ".join(v.labels))
    if hasattr(v, "objects") and v.objects:
        parts.append("objects: " + ", ".join(v.objects))
    if hasattr(v, "ocr_text") and v.ocr_text:
        parts.append(f'text: "{v.ocr_text[:80]}"')
    return "; ".join(parts) if parts else "nothing specific"


def prepare_composition_context(
    transcript: str,
    history_messages: list[ChatMessage],
    visual_history: list[VisualContext | VisionResult],
    current_visual: VisionResult | VisualContext,
    *,
    turn_id: str | None = None,
    named_anchors: dict[str, VisualContext | VisionResult] | None = None,
) -> CompositionInput:
    """
    Build structured context for hybrid response composition.
    Returns CompositionInput with mode, context blocks, and fallback text.
    """
    intent = detect_memory_intent(transcript)
    current_summary = _visual_summary(current_visual)
    labels = list(current_visual.labels)[:5] if hasattr(current_visual, "labels") and current_visual.labels else []
    objects = list(current_visual.objects)[:3] if hasattr(current_visual, "objects") and current_visual.objects else []
    ocr_text = (current_visual.ocr_text or "").strip() if hasattr(current_visual, "ocr_text") else ""

    anchors_summary = ""
    if named_anchors:
        parts = []
        for alias, anchor_visual in named_anchors.items():
            s = _visual_summary(anchor_visual)
            parts.append(f"{alias}: {s}")
        anchors_summary = "; ".join(parts)

    if intent == MemoryIntent.RECALL_NAMED_ENTITY:
        anchor = build_memory_anchor(transcript, current_visual, turn_id)
        fallback = f"I'll remember that. You're showing: {current_summary}."
        return CompositionInput(
            mode="recall_named_entity",
            memory_used=True,
            anchor_to_store=anchor,
            user_transcript=transcript,
            current_visual_summary=current_summary,
            current_labels=labels,
            current_objects=objects,
            current_ocr_text=ocr_text,
            fallback_text=fallback,
        )

    if intent == MemoryIntent.NONE:
        return CompositionInput(
            mode="current_only",
            memory_used=False,
            anchor_to_store=None,
            user_transcript=transcript,
            current_visual_summary=current_summary,
            current_labels=labels,
            current_objects=objects,
            current_ocr_text=ocr_text,
            named_anchors_summary=anchors_summary,
        )

    retrieved = retrieve_context(
        intent, history_messages, visual_history, transcript,
        named_anchors=named_anchors,
    )
    if retrieved is None:
        fallback = (
            "I don't have enough conversation history yet to answer that. "
            "Try asking again after we've discussed a few items."
        )
        return CompositionInput(
            mode="insufficient_history",
            memory_used=True,
            anchor_to_store=None,
            user_transcript=transcript,
            current_visual_summary=current_summary,
            current_labels=labels,
            current_objects=objects,
            current_ocr_text=ocr_text,
            fallback_text=fallback,
        )

    prior_summary = _visual_summary(retrieved.visual)
    prior_resp = retrieved.assistant_message.text if retrieved.assistant_message else "I don't have that response."
    turn_label = retrieved.turn_label

    if intent == MemoryIntent.COMPARE:
        return CompositionInput(
            mode="compare",
            memory_used=True,
            anchor_to_store=None,
            user_transcript=transcript,
            current_visual_summary=current_summary,
            current_labels=labels,
            current_objects=objects,
            current_ocr_text=ocr_text,
            prior_visual_summary=prior_summary,
            prior_response=prior_resp,
            turn_label=turn_label,
            named_anchors_summary=anchors_summary,
        )

    return CompositionInput(
        mode="memory_reference",
        memory_used=True,
        anchor_to_store=None,
        user_transcript=transcript,
        current_visual_summary=current_summary,
        current_labels=labels,
        current_objects=objects,
        current_ocr_text=ocr_text,
        prior_visual_summary=prior_summary,
        prior_response=prior_resp,
        turn_label=turn_label,
        named_anchors_summary=anchors_summary,
    )
