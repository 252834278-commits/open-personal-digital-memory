from opdm.cognitive.report import build_cognitive_report, validate_report


def sample(memory_id, category, memory_type="confirmed_fact", status="confirmed", source_type="interview"):
    return {
        "memory_id": memory_id,
        "category": category,
        "title": "Synthetic evidence " + memory_id,
        "content": "Fictional test evidence for " + category,
        "memory_type": memory_type,
        "status": status,
        "source_type": source_type,
        "source_ref": "SYN-SOURCE-" + memory_id,
        "source_context": "Synthetic interview question",
        "event_date_start": None,
        "recorded_at": "2027-01-01",
    }


def test_report_contains_five_models_and_evidence_references():
    records = [
        sample("SYN-001", "career"),
        sample("SYN-002", "personality", "personal_opinion"),
        sample("SYN-003", "thinking_patterns"),
        sample("SYN-004", "values"),
        sample("SYN-005", "future_plans"),
    ]
    report = build_cognitive_report(records, report_id="SYN-REPORT-001")
    assert set(report["models"]) == {
        "life_experience", "personality_behavior", "thinking_decisions",
        "values_motivation", "goals_development"
    }
    assert report["models"]["life_experience"]["evidence"][0]["memory_id"] == "SYN-001"
    assert report["models"]["personality_behavior"]["evidence"][0]["memory_type"] == "personal_opinion"


def test_unapproved_and_ai_observation_records_are_not_used_as_confirmed_evidence():
    records = [
        sample("SYN-006", "career", status="pending_review"),
        sample("SYN-007", "career", memory_type="ai_observation"),
        sample("SYN-008", "career", memory_type="needs_confirmation"),
    ]
    report = build_cognitive_report(records)
    assert report["models"]["life_experience"]["evidence"] == []
    assert report["models"]["life_experience"]["evidence_count"] == 0


def test_ai_observations_are_separated_and_never_presented_as_facts():
    records = [sample("SYN-009", "personality", "ai_observation", status="pending_review")]
    report = build_cognitive_report(records)
    assert len(report["ai_observations_pending_review"]) == 1
    assert report["models"]["personality_behavior"]["evidence"] == []


def test_thin_evidence_is_flagged_without_inventing_a_conclusion():
    report = build_cognitive_report([sample("SYN-010", "career")])
    model = report["models"]["life_experience"]
    assert model["assessment_status"] == "insufficient_evidence"
    assert model["summary"] is None
    assert model["limitations"]


def test_unknown_categories_are_not_silently_assigned_to_a_model():
    report = build_cognitive_report([sample("SYN-011", "miscellaneous")])
    assert report["unmapped_records"][0]["memory_id"] == "SYN-011"


def test_report_validation_rejects_evidence_without_memory_reference():
    report = build_cognitive_report([sample("SYN-012", "career")])
    report["models"]["life_experience"]["evidence"][0].pop("memory_id")
    try:
        validate_report(report)
    except ValueError as exc:
        assert "memory_id" in str(exc)
    else:
        raise AssertionError("Expected invalid evidence reference to be rejected")
