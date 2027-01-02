from pathlib import Path

from opdm.archive.database import initialize_database
from opdm.archive.importer import import_records
from opdm.cli import main


def test_review_cli_lists_and_confirms_candidate(tmp_path: Path, capsys):
    db = tmp_path / "review-cli.sqlite"
    initialize_database(db)
    import_records(db, [{
        "memory_id": "SYN-REVIEW-CLI-001", "category": "career",
        "title": "Synthetic candidate", "content": "Synthetic content",
        "memory_type": "needs_confirmation", "source_type": "interview",
        "recorded_at": "2027-01-01", "status": "pending_review"
    }], commit=True)
    assert main(["review", "list", "--db", str(db)]) == 0
    assert "SYN-REVIEW-CLI-001" in capsys.readouterr().out
    assert main([
        "review", "decide", "--db", str(db), "--memory-id", "SYN-REVIEW-CLI-001",
        "--decision", "confirm", "--expected-status", "pending_review",
        "--memory-type", "personal_opinion", "--reason", "Synthetic review"
    ]) == 0
    assert '"status": "confirmed"' in capsys.readouterr().out


def test_review_cli_requires_confirmed_type(tmp_path: Path, capsys):
    db = tmp_path / "review-cli.sqlite"
    initialize_database(db)
    import_records(db, [{
        "memory_id": "SYN-REVIEW-CLI-002", "category": "career",
        "title": "Synthetic candidate", "content": "Synthetic content",
        "memory_type": "needs_confirmation", "source_type": "interview",
        "recorded_at": "2027-01-01", "status": "pending_review"
    }], commit=True)
    assert main([
        "review", "decide", "--db", str(db), "--memory-id", "SYN-REVIEW-CLI-002",
        "--decision", "confirm", "--expected-status", "pending_review"
    ]) == 2
    assert "confirmed_fact or personal_opinion" in capsys.readouterr().err
