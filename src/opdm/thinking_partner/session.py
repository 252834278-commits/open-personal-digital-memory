"""Local multi-turn Thinking Partner session storage."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
from uuid import uuid4


def create_session(session_id: str | None = None) -> dict:
    return {
        "schema_version": "1.0",
        "session_id": session_id or "CHAT-" + uuid4().hex,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "turns": [],
    }


def _validate(state: dict) -> None:
    if not isinstance(state, dict) or state.get("schema_version") != "1.0":
        raise ValueError("Unsupported Thinking Partner session schema")
    if not isinstance(state.get("session_id"), str) or not isinstance(state.get("turns"), list):
        raise ValueError("Invalid Thinking Partner session")
    for turn in state["turns"]:
        if not all(isinstance(turn.get(key), str) for key in ("question", "answer", "created_at")):
            raise ValueError("Invalid turn in Thinking Partner session")
        if not isinstance(turn.get("citations"), list):
            raise ValueError("Invalid citations in Thinking Partner session")


def append_turn(state: dict, question: str, answer: str, citations: list[str]) -> dict:
    _validate(state)
    if not question.strip() or not answer.strip():
        raise ValueError("Question and answer must not be empty")
    updated = deepcopy(state)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    updated["turns"].append({
        "question": question.strip(),
        "answer": answer.strip(),
        "citations": list(dict.fromkeys(citations)),
        "created_at": now,
    })
    updated["updated_at"] = now
    return updated


def history_for_prompt(state: dict, *, max_turns: int = 6) -> list[dict[str, str]]:
    _validate(state)
    if not 1 <= max_turns <= 20:
        raise ValueError("max_turns must be between 1 and 20")
    history = []
    for turn in state["turns"][-max_turns:]:
        history.append({"role": "user", "content": turn["question"]})
        history.append({"role": "assistant", "content": turn["answer"]})
    return history


def save_session(state: dict, path: str | Path, *, overwrite: bool = True) -> Path:
    _validate(state)
    destination = Path(path).expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(state, ensure_ascii=False, indent=2) + "\n"
    if not overwrite:
        with destination.open("x", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        return destination
    fd, name = tempfile.mkstemp(prefix=".athena-chat-", dir=destination.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


def load_session(path: str | Path) -> dict:
    source = Path(path).expanduser()
    if not source.is_file():
        raise FileNotFoundError(f"Thinking Partner session not found: {source}")
    try:
        state = json.loads(source.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid Thinking Partner session JSON: {exc}") from exc
    _validate(state)
    return state
