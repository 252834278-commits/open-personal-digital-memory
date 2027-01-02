import json
from pathlib import Path

from opdm.archive.database import initialize_database
from opdm.archive.importer import import_records
from opdm.cli import main


def seed(db):
    initialize_database(db)
    import_records(db, [{
        "memory_id": "SYN-REV-CLI-001", "category": "career",
        "title": "Synthetic title", "content": "Synthetic original content",
        "memory_type": "confirmed_fact", "source_type": "interview",
        "event_date_start": "2022", "recorded_at": "2027-01-01",
        "status": "confirmed"
    }], commit=True)


def test_revise_cli_reads_change_file_and_creates_candidate(tmp_path: Path, capsys):
    db = tmp_path / "revise.sqlite"
    changes = tmp_path / "changes.json"
    seed(db)
    changes.write_text(json.dumps({"content": "Synthetic corrected content"}), encoding="utf-8")
    result = main([
        "revise", "--db", str(db), "--memory-id", "SYN-REV-CLI-001",
        "--revision-id", "SYN-REV-CLI-002", "--changes-file", str(changes),
        "--reason", "Synthetic correction"
    ])
    assert result == 0
    assert '"new_status": "pending_review"' in capsys.readouterr().out


def test_conflicts_cli_returns_human_review_candidates(tmp_path: Path, capsys):
    db = tmp_path / "conflicts.sqlite"
    seed(db)
    assert main(["conflicts", "--db", str(db)]) == 0
    assert "[]" in capsys.readouterr().out
