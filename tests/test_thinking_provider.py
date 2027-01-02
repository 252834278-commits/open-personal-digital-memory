from opdm.thinking_partner.provider import ThinkingProvider, ask_with_provider


class FakeProvider:
    def __init__(self):
        self.messages = None

    def complete(self, messages):
        self.messages = messages
        return "This answer cites [SYN-TP-010]."


def test_provider_is_explicitly_injected_and_receives_evidence_messages():
    provider = FakeProvider()
    result = ask_with_provider(
        provider,
        [{"memory_id": "SYN-TP-010", "title": "Career", "content": "Synthetic career detail",
          "memory_type": "confirmed_fact", "status": "confirmed", "category": "career",
          "source_type": "interview", "source_ref": "SYN-SRC-010"}],
        "career",
    )
    assert result["answer"] == "This answer cites [SYN-TP-010]."
    assert result["citations"][0]["memory_id"] == "SYN-TP-010"
    assert provider.messages[0]["role"] == "system"


def test_provider_result_is_rejected_if_empty():
    class EmptyProvider:
        def complete(self, messages):
            return "  "

    try:
        ask_with_provider(EmptyProvider(), [], "Question")
    except ValueError as exc:
        assert "empty" in str(exc)
    else:
        raise AssertionError("Expected empty provider response to fail")


def test_provider_marks_unsupported_memory_citations():
    class UnsupportedCitationProvider:
        def complete(self, messages):
            return "Unsupported claim [SYN-MEM-NOT-IN-CONTEXT]."

    result = ask_with_provider(
        UnsupportedCitationProvider(),
        [{"memory_id": "SYN-MEM-011", "title": "Career", "content": "Synthetic career",
          "memory_type": "confirmed_fact", "status": "confirmed", "category": "career",
          "source_type": "interview", "source_ref": "SYN-SRC-011"}],
        "career",
    )
    assert result["citation_validation_passed"] is False
    assert result["unsupported_citations"] == ["SYN-MEM-NOT-IN-CONTEXT"]
