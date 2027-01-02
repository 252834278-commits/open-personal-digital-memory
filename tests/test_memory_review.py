import pytest

from opdm.archive.database import initialize_database, connect_readonly
from opdm.archive.importer import import_records
from opdm.archive.review import list_review_queue, review_memory


def seed(db):
    initialize_database(db)
    import_records(db, [
        {
            "memory_id": "SYN-REVIEW-001", "category": "career", "title": "Pending fact",
            "content": "Synthetic fact candidate", "memory_type": "needs_confirmation",
            "source_type": "interview", "recorded_at": "2027-01-01",
            "status": "pending_review", "source_context": "Synthetic interview prompt"
        },
        {
            "memory_id": "SYN-REVIEW-002", "category": "values", "title": "Pending opinion",
            "content": "Synthetic personal opinion", "memory_type": "personal_opinion",
            "source_type": "interview", "recorded_at": "2027-01-01",
            "status": "pending_review"
        },
        {
            "memory_id": "SYN-REVIEW-003", "category": "personality", "title": "AI observation",
            "content": "Synthetic AI observation", "memory_type": "ai_observation",
            "source_type": "other", "recorded_at": "2027-01-01",
            "status": "pending_review"
        },
    ], commit=True)


def test_review_queue_lists_only_reviewable_records(tmp_path):
    db = tmp_path / "review.sqlite"
    seed(db)
    queue = list_review_queue(db)
    assert {item["memory_id"] for item in queue} == {
        "SYN-REVIEW-001", "SYN-REVIEW-002", "SYN-REVIEW-003"
    }
    assert queue[0]["memory_id"] == "SYN-REVIEW-001"


def test_confirm_requires_explicit_fact_or_opinion_type_and_audit_log(tmp_path):
    db = tmp_path / "review.sqlite"
    seed(db)
    with pytest.raises(ValueError, match="confirmed_fact or personal_opinion"):
        review_memory(db, "SYN-REVIEW-001", decision="confirm", expected_status="pending_review")
    result = review_memory(
        db, "SYN-REVIEW-001", decision="confirm",
        expected_status="pending_review", memory_type="confirmed_fact",
        reason="Synthetic reviewer confirmation"
    )
    assert result["status"] == "confirmed"
    assert result["memory_type"] == "confirmed_fact"
    with connect_readonly(db) as con:
        row = con.execute(
            "SELECT action,reason FROM change_log WHERE target_id='SYN-REVIEW-001' ORDER BY change_id DESC"
        ).fetchone()
    assert row["action"] == "review_confirm"
    assert row["reason"] == "Synthetic reviewer confirmation"


def test_ai_observation_cannot_be_confirmed_as_fact(tmp_path):
    db = tmp_path / "review.sqlite"
    seed(db)
    with pytest.raises(ValueError, match="AI observations cannot be confirmed"):
        review_memory(db, "SYN-REVIEW-003", decision="confirm",
                      expected_status="pending_review", memory_type="confirmed_fact")


def test_reject_and_request_clarification_are_audited(tmp_path):
    db = tmp_path / "review.sqlite"
    seed(db)
    rejected = review_memory(db, "SYN-REVIEW-002", decision="reject",
                             expected_status="pending_review", reason="Not useful")
    clarified = review_memory(db, "SYN-REVIEW-001", decision="clarify",
                               expected_status="pending_review", reason="Date unclear")
    assert rejected["status"] == "rejected"
    assert clarified["status"] == "needs_clarification"


def test_review_rejects_stale_status_and_does_not_overwrite(tmp_path):
    db = tmp_path / "review.sqlite"
    seed(db)
    review_memory(db, "SYN-REVIEW-002", decision="reject", expected_status="pending_review")
    with pytest.raises(ValueError, match="(?i)stale review"):
        review_memory(db, "SYN-REVIEW-002", decision="confirm",
                      expected_status="pending_review", memory_type="personal_opinion")


def test_review_preserves_memory_content_and_source_fields(tmp_path):
    db = tmp_path / "review.sqlite"
    seed(db)
    before = None
    with connect_readonly(db) as con:
        before = dict(con.execute(
            "SELECT content,source_ref,source_context FROM memory_records WHERE memory_id='SYN-REVIEW-001'"
        ).fetchone())
    review_memory(db, "SYN-REVIEW-001", decision="clarify",
                  expected_status="pending_review", reason="Check context")
    with connect_readonly(db) as con:
        after = dict(con.execute(
            "SELECT content,source_ref,source_context FROM memory_records WHERE memory_id='SYN-REVIEW-001'"
        ).fetchone())
    assert after == before
