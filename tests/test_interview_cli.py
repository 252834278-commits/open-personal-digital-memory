from pathlib import Path
import io
import json

import pytest

from opdm.cli import main


def test_interview_init_creates_state_and_progress(tmp_path: Path, capsys) -> None:
    state = tmp_path / "session.json"
    assert main(["interview", "init", "--state", str(state), "--session-id", "SYN-CLI-INT-001"]) == 0
    assert state.exists()
    capsys.readouterr()
    assert main(["interview", "progress", "--state", str(state)]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["total_dimensions"] == 9
    assert output["counts"]["not_covered"] == 9


def test_interview_next_returns_single_question(tmp_path: Path, capsys) -> None:
    state = tmp_path / "session.json"
    main(["interview", "init", "--state", str(state)])
    capsys.readouterr()
    assert main(["interview", "next", "--state", str(state)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert "question" in result
    assert "dimension_id" in result


def test_interview_answer_reads_stdin_and_creates_candidate(tmp_path: Path, monkeypatch, capsys) -> None:
    state = tmp_path / "session.json"
    main(["interview", "init", "--state", str(state)])
    capsys.readouterr()
    from opdm.interview.engine import load_session, select_next_question
    current = load_session(state)
    question = select_next_question(current)
    monkeypatch.setattr("sys.stdin", io.StringIO("A fictional answer from a synthetic participant."))
    assert main(["interview", "answer", "--state", str(state),
                 "--dimension", question["dimension_id"], "--question-id", question["question_id"]]) == 0
    candidate = json.loads(capsys.readouterr().out)
    assert candidate["status"] == "pending_review"
    assert candidate["memory_id"] is None
    saved = load_session(state)
    assert saved["questions_asked"] == 1


def test_interview_init_refuses_to_overwrite_existing_state(tmp_path: Path, capsys) -> None:
    state = tmp_path / "session.json"
    state.write_text("preserve", encoding="utf-8")
    assert main(["interview", "init", "--state", str(state)]) == 2
    capsys.readouterr()
    assert state.read_text(encoding="utf-8") == "preserve"
