from app.services.memory_service import MemoryIntent, detect_memory_intent


def test_audit_natural_current_frame() -> None:
    assert detect_memory_intent("what am I looking at") == MemoryIntent.NONE
    assert detect_memory_intent("what do you see") == MemoryIntent.NONE
    assert detect_memory_intent("what's in this image") == MemoryIntent.NONE


def test_audit_memory_phrases() -> None:
    assert detect_memory_intent("do you remember what I showed you") == MemoryIntent.REFERENCE_LAST
    assert detect_memory_intent("what did I show you before") == MemoryIntent.REFERENCE_EARLIER
    assert detect_memory_intent("who was the person I showed you") == MemoryIntent.REFERENCE_LAST


def test_audit_compare_phrases() -> None:
    assert detect_memory_intent("compare this with the previous one") == MemoryIntent.COMPARE
    assert detect_memory_intent("how does this compare to the first one") == MemoryIntent.COMPARE


def test_audit_label_assignment() -> None:
    assert detect_memory_intent("this person is Jorge") == MemoryIntent.RECALL_NAMED_ENTITY
    assert detect_memory_intent("this is my phone") == MemoryIntent.RECALL_NAMED_ENTITY
