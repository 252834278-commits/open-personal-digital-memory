import io
import json
from pathlib import Path

from opdm.archive.database import initialize_database
from opdm.archive.importer import import_records
from opdm.cli import main


class FakeProvider:
    def __init__(self, **kwargs):
        self.kwargs = kwargs

    def complete(self, messages):
        return "A grounded answer [SYN-CHAT-MEM-001]."


def test_chat_init_and_ask_persist_local_multi_turn_session(tmp_path: Path, monkeypatch, capsys):
    db = tmp_path / "archive.sqlite"
    session = tmp_path / "chat.session.json"
    initialize_database(db)
    import_records(db, [{
        "memory_id": "SYN-CHAT-MEM-001", "category": "career", "title": "Career choice",
        "content": "Synthetic career evidence", "memory_type": "confirmed_fact",
        "source_type": "interview", "recorded_at": "2027-01-01", "status": "confirmed"
    }], commit=True)
    monkeypatch.setattr("opdm.cli.OpenAICompatibleProvider", FakeProvider)
    assert main(["chat", "init", "--session", str(session)]) == 0
    capsys.readouterr()
    monkeypatch.setattr("sys.stdin", io.StringIO("career"))
    assert main(["chat", "ask", "--db", str(db), "--session", str(session),
                 "--question-file", "-", "--model", "synthetic-model",
                 "--base-url", "http://127.0.0.1:1234/v1",
                 "--allow-model-processing"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["citation_validation_passed"] is True
    saved = json.loads(session.read_text(encoding="utf-8"))
    assert len(saved["turns"]) == 1
    assert saved["turns"][0]["citations"] == ["SYN-CHAT-MEM-001"]


def test_chat_requires_explicit_model_processing_consent(tmp_path: Path, monkeypatch, capsys):
    db = tmp_path / "archive.sqlite"
    session = tmp_path / "chat.session.json"
    initialize_database(db)
    from opdm.thinking_partner.session import save_session, create_session
    save_session(create_session(), session, overwrite=False)
    monkeypatch.setattr("sys.stdin", io.StringIO("career"))
    result = main(["chat", "ask", "--db", str(db), "--session", str(session),
                   "--question-file", "-", "--model", "synthetic-model",
                   "--base-url", "http://127.0.0.1:1234/v1"])
    assert result == 2
    assert "allow_model_processing" in capsys.readouterr().err


def test_chat_refuses_missing_session_and_does_not_create_it(tmp_path: Path, monkeypatch, capsys):
    db = tmp_path / "archive.sqlite"
    session = tmp_path / "missing.session.json"
    initialize_database(db)
    monkeypatch.setattr("sys.stdin", io.StringIO("career"))
    result = main(["chat", "ask", "--db", str(db), "--session", str(session),
                   "--question-file", "-", "--model", "synthetic-model",
                   "--base-url", "http://127.0.0.1:1234/v1",
                   "--allow-model-processing"])
    assert result == 2
    assert not session.exists()
