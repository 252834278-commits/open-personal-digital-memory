"""Local, evidence-grounded context retrieval for the ATHENA thinking partner."""
from __future__ import annotations

import re
from typing import Any

APPROVED_TYPES = {"confirmed_fact", "personal_opinion"}
STOP_WORDS = {
    "the", "and", "for", "that", "this", "with", "from", "what", "when",
    "where", "which", "would", "could", "should", "about", "have", "has",
    "your", "you", "are", "was", "were", "how", "can", "does", "did",
    "的", "了", "和", "是", "我", "你", "他", "她", "它", "在", "有",
    "什么", "怎么", "如何", "哪些", "为什么", "一个", "这个", "那个",
}


def _terms(value: str) -> set[str]:
    words = re.findall(r"[A-Za-z0-9_]{2,}|[\u4e00-\u9fff]", value.lower())
    return {word for word in words if word not in STOP_WORDS}


def _eligible(record: dict) -> bool:
    return (
        record.get("memory_type") in APPROVED_TYPES
        and record.get("status") == "confirmed"
        and record.get("is_current", 1) not in (0, False)
    )


def retrieve_evidence(
    records: list[dict],
    query: str,
    *,
    limit: int = 12,
) -> list[dict]:
    """Return approved records ranked by simple lexical overlap; never infer facts."""
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    query_terms = _terms(query)
    ranked = []
    for record in records:
        if not isinstance(record, dict) or not record.get("memory_id"):
            continue
        if not _eligible(record):
            continue
        searchable = " ".join(
            str(record.get(field) or "")
            for field in ("title", "content", "category", "source_context")
        )
        record_terms = _terms(searchable)
        overlap = len(query_terms & record_terms)
        if not query_terms or overlap == 0:
            continue
        ranked.append((overlap, record))
    ranked.sort(key=lambda item: (-item[0], item[1]["memory_id"]))
    results = []
    for score, record in ranked[:limit]:
        results.append({
            "memory_id": record["memory_id"],
            "title": record.get("title"),
            "content": record.get("content"),
            "category": record.get("category"),
            "memory_type": record.get("memory_type"),
            "source_type": record.get("source_type"),
            "source_ref": record.get("source_ref"),
            "source_context": record.get("source_context"),
            "event_date_start": record.get("event_date_start"),
            "event_date_end": record.get("event_date_end"),
            "recorded_at": record.get("recorded_at"),
            "relevance_score": score,
        })
    return results


def build_context_pack(
    records: list[dict],
    query: str,
    *,
    limit: int = 12,
    max_chars: int = 6000,
) -> dict:
    """Build a bounded context with explicit citations and governance instructions."""
    if max_chars < 100:
        raise ValueError("max_chars must be at least 100")
    evidence = retrieve_evidence(records, query, limit=limit)
    chunks = []
    citations = []
    used = 0
    for item in evidence:
        excerpt = (
            f"[{item['memory_id']}] type={item['memory_type']}; "
            f"category={item.get('category')}; title={item.get('title') or ''}; "
            f"content={item.get('content') or ''}; "
            f"source={item.get('source_type') or ''}:{item.get('source_ref') or ''}; "
            f"context={item.get('source_context') or ''}; "
            f"event_date={item.get('event_date_start') or 'unknown'}; "
            f"recorded_at={item.get('recorded_at') or 'unknown'}"
        )
        remaining = max_chars - used
        if remaining <= 0:
            break
        if len(excerpt) > remaining:
            excerpt = excerpt[:remaining]
        chunks.append(excerpt)
        citations.append({
            "memory_id": item["memory_id"],
            "memory_type": item["memory_type"],
            "source_type": item.get("source_type"),
            "source_ref": item.get("source_ref"),
            "truncated": len(excerpt) < len(
                f"[{item['memory_id']}] type={item['memory_type']}; "
                f"category={item.get('category')}; title={item.get('title') or ''}; "
                f"content={item.get('content') or ''}; "
                f"source={item.get('source_type') or ''}:{item.get('source_ref') or ''}; "
                f"context={item.get('source_context') or ''}; "
                f"event_date={item.get('event_date_start') or 'unknown'}; "
                f"recorded_at={item.get('recorded_at') or 'unknown'}"
            ),
        })
        used += len(excerpt) + 1
    return {
        "query": query,
        "evidence_status": "evidence_available" if citations else "no_approved_evidence",
        "context": "\n".join(chunks),
        "citations": citations,
        "usage_rules": [
            "Use only the supplied evidence to make claims about this person.",
            "Do not treat AI observations as facts.",
            "Distinguish confirmed facts from personal opinions.",
            "If evidence is missing or conflicting, say so explicitly.",
            "Do not infer event dates, motives, or stable traits without evidence.",
            "Cite memory IDs for every personal claim.",
            "The user retains final decision authority.",
        ],
    }


def build_messages(
    records: list[dict],
    question: str,
    *,
    max_chars: int = 6000,
    conversation_history: list[dict[str, str]] | None = None,
) -> list[dict[str, str]]:
    """Build provider-neutral messages; this function performs no network request."""
    pack = build_context_pack(records, question, max_chars=max_chars)
    system = (
        "You are ATHENA, an evidence-grounded personal thinking partner. "
        "Use only supplied approved evidence for claims about the user. "
        "Separate facts from opinions, state uncertainty, identify counterexamples, "
        "and cite memory IDs. Never invent personal history. "
        "AI observations are hypotheses, not facts. The user decides."
    )
    user_content = (
        f"Question:\n{question}\n\n"
        f"Approved personal evidence:\n{pack['context'] or '[No approved evidence found]'}\n\n"
        f"Evidence status: {pack['evidence_status']}\n"
        f"Usage rules:\n- " + "\n- ".join(pack["usage_rules"])
    )
    history = conversation_history or []
    if any(
        item.get("role") not in {"user", "assistant"}
        or not isinstance(item.get("content"), str)
        for item in history
    ):
        raise ValueError("conversation_history must contain user/assistant text messages only")
    return [{"role": "system", "content": system}, *history, {"role": "user", "content": user_content}]


def build_context_from_database(db_path: str, query: str, *, limit: int = 12, max_chars: int = 6000) -> dict:
    """Retrieve approved records from SQLite in read-only mode."""
    from opdm.archive.database import connect_readonly

    with connect_readonly(db_path) as con:
        rows = con.execute(
            """SELECT memory_id,title,content,category,memory_type,status,source_type,
                      source_ref,source_context,event_date_start,event_date_end,recorded_at,is_current
               FROM memory_records WHERE status='confirmed' AND is_current=1
               AND memory_type IN ('confirmed_fact','personal_opinion')
               ORDER BY recorded_at DESC"""
        ).fetchall()
        records = [dict(row) for row in rows]
    return build_context_pack(records, query, limit=limit, max_chars=max_chars)


def load_approved_records(db_path: str) -> list[dict]:
    """Load only approved/current personal records through a read-only connection."""
    from opdm.archive.database import connect_readonly

    with connect_readonly(db_path) as con:
        rows = con.execute(
            """SELECT memory_id,title,content,category,memory_type,status,source_type,
                      source_ref,source_context,event_date_start,event_date_end,recorded_at,is_current
               FROM memory_records WHERE status='confirmed' AND is_current=1
               AND memory_type IN ('confirmed_fact','personal_opinion')
               ORDER BY recorded_at DESC"""
        ).fetchall()
        return [dict(row) for row in rows]
