"""Optional provider contract for the ATHENA thinking partner."""
from typing import Protocol
import re

from opdm.thinking_partner.context import build_context_pack, build_messages


class ThinkingProvider(Protocol):
    def complete(self, messages: list[dict[str, str]]) -> str:
        """Return a model response for the supplied provider-neutral messages."""
        ...


def ask_with_provider(
    provider: ThinkingProvider,
    records: list[dict],
    question: str,
    *,
    max_chars: int = 6000,
    conversation_history: list[dict[str, str]] | None = None,
) -> dict:
    """Call an explicitly supplied provider and validate its memory-ID citations."""
    if provider is None or not callable(getattr(provider, "complete", None)):
        raise TypeError("An explicit ThinkingProvider with complete(messages) is required")
    pack = build_context_pack(records, question, max_chars=max_chars)
    messages = build_messages(
        records, question, max_chars=max_chars, conversation_history=conversation_history
    )
    answer = provider.complete(messages)
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Thinking provider returned an empty response")
    cited_ids = list(dict.fromkeys(re.findall(r"\[([A-Za-z0-9_-]+)\]", answer)))
    available_ids = {item["memory_id"] for item in pack["citations"]}
    unsupported = [memory_id for memory_id in cited_ids if memory_id not in available_ids]
    return {
        "answer": answer.strip(),
        "citations": pack["citations"],
        "cited_memory_ids": cited_ids,
        "unsupported_citations": unsupported,
        "citation_validation_passed": not unsupported,
        "evidence_status": pack["evidence_status"],
        "provider_supplied_by_caller": True,
    }
