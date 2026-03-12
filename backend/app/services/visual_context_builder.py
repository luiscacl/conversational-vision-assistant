from __future__ import annotations

import re

from ..models import VisionResult, VisualContext

MAX_SUMMARY_CHARS = 200
MAX_KEYWORDS = 20
MAX_OCR_FOR_KEYWORDS = 100


def build_visual_context(visual: VisionResult) -> VisualContext:
    """
    Derive enriched VisualContext from VisionResult.
    """
    labels = list(visual.labels)[:5]
    objects = list(visual.objects)[:3]
    ocr_text = (visual.ocr_text or "").strip()

    summary = _build_summary(labels, objects, ocr_text)
    keywords = _extract_keywords(labels, objects, ocr_text)
    confidence = _compute_confidence(labels, objects, ocr_text)

    return VisualContext(
        labels=labels,
        ocr_text=ocr_text,
        objects=objects,
        summary=summary,
        keywords=keywords,
        confidence=confidence,
        duration_ms=visual.duration_ms,
    )


def _build_summary(labels: list[str], objects: list[str], ocr_text: str) -> str:
    parts: list[str] = []
    if labels:
        parts.append(f"I see: {', '.join(labels)}.")
    if objects:
        parts.append(f"Main objects: {', '.join(objects)}.")
    if ocr_text:
        truncated = ocr_text[:MAX_OCR_FOR_KEYWORDS] + ("..." if len(ocr_text) > MAX_OCR_FOR_KEYWORDS else "")
        parts.append(f"Visible text: \"{truncated}\".")
    if not parts:
        return "No specific visual content identified."
    text = " ".join(parts)
    return text[:MAX_SUMMARY_CHARS] + ("..." if len(text) > MAX_SUMMARY_CHARS else "")


def _extract_keywords(labels: list[str], objects: list[str], ocr_text: str) -> list[str]:
    seen: set[str] = set()
    keywords: list[str] = []

    for item in labels + objects:
        token = item.lower().strip()
        if token and token not in seen and len(token) >= 2:
            seen.add(token)
            keywords.append(token)
            if len(keywords) >= MAX_KEYWORDS:
                return keywords

    if ocr_text and len(keywords) < MAX_KEYWORDS:
        tokens = re.findall(r"\b[a-záéíóúñ]{2,}\b", ocr_text.lower())
        for t in tokens:
            if t not in seen and t not in {"the", "and", "for", "with", "this", "that"}:
                seen.add(t)
                keywords.append(t)
                if len(keywords) >= MAX_KEYWORDS:
                    break

    return keywords


def _compute_confidence(labels: list[str], objects: list[str], ocr_text: str) -> str:
    if labels or objects:
        return "high"
    if ocr_text:
        return "medium"
    return "empty"
