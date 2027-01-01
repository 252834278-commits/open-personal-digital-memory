import json
from pathlib import Path

from opdm.archive.database import initialize_database
from opdm.archive.importer import import_records
from opdm.cli import main


def test_cognitive_report_cli_writes_evidence_linked_report(tmp_path: Path, capsys) -> None:
    db = tmp_path / "archive.sqlite"
    output = tmp_path / "report.json"
    initialize_database(db)
    import_records(db, [
        {
            "memory_id": "SYN-COG-CLI-001", "category": "career",
            "title": "Synthetic career memory", "content": "Fictional content.",
            "memory_type": "confirmed_fact", "source_type": "interview",
            "recorded_at": "2027-01-01", "status": "confirmed"
        },
        {
            "memory_id": "SYN-COG-CLI-002", "category": "career",
            "title": "Synthetic second career memory", "content": "Fictional content two.",
            "memory_type": "personal_opinion", "source_type": "interview",
            "recorded_at": "2027-01-01", "status": "confirmed"
        },
    ], commit=True)
    assert main(["cognitive-report", "--db", str(db), "--output", str(output)]) == 0
    capsys.readouterr()
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["models"]["life_experience"]["evidence_count"] == 2
    assert report["models"]["life_experience"]["summary"] is None


def test_cognitive_report_cli_refuses_to_overwrite_existing_report(tmp_path: Path, capsys) -> None:
    db = tmp_path / "archive.sqlite"
    output = tmp_path / "report.json"
    initialize_database(db)
    output.write_text("preserve", encoding="utf-8")
    assert main(["cognitive-report", "--db", str(db), "--output", str(output)]) == 2
    capsys.readouterr()
    assert output.read_text(encoding="utf-8") == "preserve"
