"""Optional provider contract for the ATHENA thinking partner.

No concrete network provider is enabled by default. Callers must explicitly
construct and pass a provider implementation.
"""
from typing import Protocol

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
) -> dict:
    """Call an explicitly supplied provider and return its answer with citations."""
    if provider is None or not callable(getattr(provider, "complete", None)):
        raise TypeError("An explicit ThinkingProvider with complete(messages) is required")
    pack = build_context_pack(records, question, max_chars=max_chars)
    messages = build_messages(records, question, max_chars=max_chars)
    answer = provider.complete(messages)
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Thinking provider returned an empty response")
    return {
        "answer": answer.strip(),
        "citations": pack["citations"],
        "evidence_status": pack["evidence_status"],
        "provider_supplied_by_caller": True,
    }
