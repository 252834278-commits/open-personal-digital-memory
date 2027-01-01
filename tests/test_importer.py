import json
from pathlib import Path

import pytest

from opdm.archive.database import initialize_database, connect_readonly
from opdm.archive.importer import import_jsonl


def record(memory_id: str = "SYN-MEM-001") -> dict:
    return {
        "memory_id": memory_id, "category": "career", "title": "Synthetic event",
        "content": "Fictional test content only.", "memory_type": "confirmed_fact",
        "source_type": "interview", "recorded_at": "2027-01-01",
        "status": "pending_review"
    }


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_import_defaults_to_dry_run(tmp_path: Path) -> None:
    db = tmp_path / "test.sqlite"
    source = tmp_path / "records.jsonl"
    initialize_database(db)
    write_jsonl(source, [record()])
    result = import_jsonl(db, source, commit=False)
    assert result.validated_records == 1
    with connect_readonly(db) as con:
        assert con.execute("SELECT COUNT(*) FROM memory_records").fetchone()[0] == 0


def test_import_commits_reviewed_record(tmp_path: Path) -> None:
    db = tmp_path / "test.sqlite"
    source = tmp_path / "records.jsonl"
    initialize_database(db)
    write_jsonl(source, [record()])
    result = import_jsonl(db, source, commit=True)
    assert result.imported_records == 1
    with connect_readonly(db) as con:
        assert con.execute("SELECT memory_id FROM memory_records").fetchone()[0] == "SYN-MEM-001"


def test_import_rejects_ai_observation_marked_confirmed(tmp_path: Path) -> None:
    db = tmp_path / "test.sqlite"
    source = tmp_path / "records.jsonl"
    initialize_database(db)
    item = record()
    item.update(memory_type="ai_observation", status="confirmed")
    write_jsonl(source, [item])
    with pytest.raises(ValueError, match="AI observations"):
        import_jsonl(db, source, commit=True)


def test_import_rejects_existing_id_without_overwrite(tmp_path: Path) -> None:
    db = tmp_path / "test.sqlite"
    source = tmp_path / "records.jsonl"
    initialize_database(db)
    write_jsonl(source, [record()])
    import_jsonl(db, source, commit=True)
    with pytest.raises(ValueError, match="already exists"):
        import_jsonl(db, source, commit=True)
