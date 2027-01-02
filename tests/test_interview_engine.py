from datetime import datetime, timezone

import pytest

from opdm.interview.engine import (
    DIMENSIONS,
    new_session,
    get_progress,
    update_dimension,
    select_next_question,
    record_answer,
)


def test_framework_defines_nine_life_dimensions() -> None:
    assert len(DIMENSIONS) == 9
    assert "career" in DIMENSIONS
    assert "values" in DIMENSIONS


def test_new_session_starts_with_all_dimensions_uncovered() -> None:
    state = new_session(session_id="SYN-SESSION-001")
    progress = get_progress(state)
    assert progress["total_dimensions"] == 9
    assert progress["counts"]["not_covered"] == 9
    assert progress["completed"] == 0


def test_next_question_returns_one_question_and_skips_deferred_topics() -> None:
    state = new_session(session_id="SYN-SESSION-002")
    state = update_dimension(state, "basic_profile", "deferred", reason="User chose to defer")
    question = select_next_question(state)
    assert question is not None
    assert question["dimension_id"] != "basic_profile"
    assert isinstance(question["question"], str)
    assert "question_id" in question


def test_completed_dimension_is_not_selected_again() -> None:
    state = new_session(session_id="SYN-SESSION-003")
    state = update_dimension(state, "basic_profile", "stage_sufficient")
    question = select_next_question(state, priority_order=["basic_profile", "career"])
    assert question["dimension_id"] == "career"


def test_update_rejects_unknown_dimension_and_status() -> None:
    state = new_session(session_id="SYN-SESSION-004")
    with pytest.raises(ValueError, match="Unknown dimension"):
        update_dimension(state, "unknown", "has_clues")
    with pytest.raises(ValueError, match="Unknown status"):
        update_dimension(state, "career", "done")


def test_record_answer_creates_review_only_candidate_without_fabricated_event_date() -> None:
    state = new_session(session_id="SYN-SESSION-005")
    question = select_next_question(state, priority_order=["career"])
    updated, candidate = record_answer(
        state,
        dimension_id="career",
        question_id=question["question_id"],
        answer="A fictional answer supplied by a test participant.",
        prompted=False,
        recorded_at="2027-01-01T00:00:00Z",
    )
    assert candidate["memory_id"] is None
    assert candidate["memory_type"] == "needs_confirmation"
    assert candidate["status"] == "pending_review"
    assert candidate["event_date_start"] is None
    assert candidate["original_expression"] == "A fictional answer supplied by a test participant."
    assert candidate["prompted"] is False
    assert updated["dimensions"]["career"]["status"] == "has_clues"
    assert len(updated["candidates"]) == 1


def test_record_answer_rejects_empty_answer() -> None:
    state = new_session(session_id="SYN-SESSION-006")
    question = select_next_question(state)
    with pytest.raises(ValueError, match="answer cannot be empty"):
        record_answer(state, dimension_id=question["dimension_id"],
                      question_id=question["question_id"], answer="   ")


def test_progress_distinguishes_deferred_from_completed() -> None:
    state = new_session(session_id="SYN-SESSION-007")
    state = update_dimension(state, "basic_profile", "deferred")
    state = update_dimension(state, "career", "stage_sufficient")
    progress = get_progress(state)
    assert progress["counts"]["deferred"] == 1
    assert progress["completed"] == 1
    assert progress["remaining"] == 7
