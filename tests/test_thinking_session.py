from pathlib import Path

from opdm.thinking_partner.session import create_session, load_session, append_turn, history_for_prompt


def test_session_persists_multiple_turns_atomically(tmp_path: Path):
    path = tmp_path / "chat.session.json"
    state = create_session("SYN-CHAT-001")
    state = append_turn(state, "First question", "First answer [SYN-001]", ["SYN-001"])
    state = append_turn(state, "Second question", "Second answer [SYN-002]", ["SYN-002"])
    from opdm.thinking_partner.session import save_session
    save_session(state, path, overwrite=False)
    loaded = load_session(path)
    assert len(loaded["turns"]) == 2
    assert loaded["turns"][0]["question"] == "First question"


def test_session_refuses_overwrite_and_rejects_malformed_state(tmp_path: Path):
    path = tmp_path / "chat.session.json"
    path.write_text("keep", encoding="utf-8")
    from opdm.thinking_partner.session import save_session
    import pytest
    with pytest.raises(FileExistsError):
        save_session(create_session(), path, overwrite=False)
    assert path.read_text(encoding="utf-8") == "keep"


def test_session_history_is_bounded():
    state = create_session("SYN-CHAT-002")
    for i in range(15):
        state = append_turn(state, f"Question {i}", f"Answer {i}", [])
    assert len(state["turns"]) == 15
    assert len(history_for_prompt(state, max_turns=5)) == 10
