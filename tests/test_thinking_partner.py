from opdm.thinking_partner.context import retrieve_evidence, build_context_pack, build_messages


def record(mid, content, memory_type="confirmed_fact", status="confirmed", category="career"):
    return {
        "memory_id": mid, "title": "Synthetic " + mid, "content": content,
        "memory_type": memory_type, "status": status, "category": category,
        "source_type": "interview", "source_ref": "SYN-SOURCE-" + mid,
        "source_context": "Synthetic interview question", "recorded_at": "2027-01-01",
        "event_date_start": None, "is_current": 1,
    }


def test_retrieval_returns_only_confirmed_current_user_records():
    records = [
        record("SYN-TP-001", "User chose a stable role after weighing family time."),
        record("SYN-TP-002", "User said autonomy is important.", "personal_opinion"),
        record("SYN-TP-003", "Pending private answer.", status="pending_review"),
        record("SYN-TP-004", "AI thinks user avoids conflict.", "ai_observation"),
        record("SYN-TP-005", "Old superseded record.", status="confirmed") | {"is_current": 0},
    ]
    results = retrieve_evidence(records, "career family")
    ids = {item["memory_id"] for item in results}
    assert ids == {"SYN-TP-001", "SYN-TP-002"}


def test_retrieval_preserves_provenance_and_distinguishes_types():
    results = retrieve_evidence([record("SYN-TP-006", "Autonomy is a stated value.", "personal_opinion")], "autonomy")
    item = results[0]
    assert item["memory_type"] == "personal_opinion"
    assert item["source_ref"] == "SYN-SOURCE-SYN-TP-006"
    assert item["source_context"] == "Synthetic interview question"


def test_context_pack_has_explicit_citations_and_bounded_size():
    records = [record("SYN-TP-007", "A" * 500), record("SYN-TP-008", "B" * 500)]
    pack = build_context_pack(records, "career", max_chars=450)
    assert len(pack["context"]) <= 450
    assert pack["citations"]
    assert all(item["memory_id"].startswith("SYN-TP-") for item in pack["citations"])
    assert any(rule.startswith("Do not treat AI observations as facts") for rule in pack["usage_rules"])


def test_messages_separate_user_question_from_retrieved_context():
    records = [record("SYN-TP-009", "A fictional career decision.")]
    messages = build_messages(records, "What can I learn from this decision?")
    assert messages[0]["role"] == "system"
    assert messages[1]["role"] == "user"
    assert "SYN-TP-009" in messages[1]["content"]
    assert "What can I learn from this decision?" in messages[1]["content"]


def test_empty_evidence_is_reported_without_inventing_personal_context():
    pack = build_context_pack([], "What is my work style?")
    assert pack["citations"] == []
    assert pack["context"] == ""
    assert pack["evidence_status"] == "no_approved_evidence"
