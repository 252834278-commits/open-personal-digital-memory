import json
from pathlib import Path

from opdm.archive.database import initialize_database
from opdm.archive.importer import import_records
from opdm.cli import main


def test_thinking_context_cli_exports_local_evidence_pack(tmp_path: Path, capsys) -> None:
    db = tmp_path / "archive.sqlite"
    output = tmp_path / "context.json"
    initialize_database(db)
    import_records(db, [{
        "memory_id": "SYN-CTX-001", "category": "career", "title": "Career choice",
        "content": "Synthetic participant chose a role to protect family time.",
        "memory_type": "confirmed_fact", "source_type": "interview",
        "recorded_at": "2027-01-01", "status": "confirmed",
        "source_context": "Synthetic interview question"
    }], commit=True)
    assert main(["thinking-context", "--db", str(db), "--query", "career family",
                 "--output", str(output)]) == 0
    capsys.readouterr()
    pack = json.loads(output.read_text(encoding="utf-8"))
    assert pack["evidence_status"] == "evidence_available"
    assert pack["citations"][0]["memory_id"] == "SYN-CTX-001"


def test_thinking_context_cli_refuses_overwrite(tmp_path: Path, capsys) -> None:
    db = tmp_path / "archive.sqlite"
    output = tmp_path / "context.json"
    initialize_database(db)
    output.write_text("preserve", encoding="utf-8")
    assert main(["thinking-context", "--db", str(db), "--query", "career",
                 "--output", str(output)]) == 2
    capsys.readouterr()
    assert output.read_text(encoding="utf-8") == "preserve"
