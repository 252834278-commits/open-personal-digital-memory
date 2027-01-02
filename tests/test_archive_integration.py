from pathlib import Path
import sqlite3

import pytest

from opdm.archive.database import initialize_database, connect_readonly
from opdm.archive.importer import import_records
from opdm.archive.integration import copy_compatible_archive


def make_archive(path: Path):
    initialize_database(path)
    import_records(path, [{
        "memory_id": "SYN-INTEGRATION-001",
        "category": "career",
        "title": "Synthetic role change",
        "content": "Synthetic source archive record",
        "memory_type": "confirmed_fact",
        "source_type": "interview",
        "recorded_at": "2021",
        "status": "confirmed",
        "source_context": "Synthetic interview",
    }], commit=True)
    with sqlite3.connect(path) as con:
        con.execute(
            "INSERT INTO people(person_id,display_name,relationship_type) VALUES (?,?,?)",
            ("SYN-PERSON-001", "Synthetic Person", "colleague"),
        )
        con.execute(
            "INSERT INTO memory_people(memory_id,person_id,role_in_memory) VALUES (?,?,?)",
            ("SYN-INTEGRATION-001", "SYN-PERSON-001", "mentioned"),
        )
        con.execute(
            "INSERT INTO life_events(event_id,title,start_date,date_precision) VALUES (?,?,?,?)",
            ("SYN-EVENT-001", "Synthetic event", "2021", "year"),
        )
        con.execute(
            "INSERT INTO event_memories(event_id,memory_id) VALUES (?,?)",
            ("SYN-EVENT-001", "SYN-INTEGRATION-001"),
        )


def test_copy_compatible_archive_preserves_all_rows_and_migrates_copy(tmp_path: Path):
    source = tmp_path / "source.sqlite"
    output = tmp_path / "integrated.sqlite"
    make_archive(source)
    before = source.read_bytes()

    result = copy_compatible_archive(source, output)

    assert result["source_modified"] is False
    assert result["output_schema_version"] == "0.2.1"
    assert result["table_counts"]["memory_records"] == 1
    assert result["table_counts"]["people"] == 1
    assert result["table_counts"]["memory_people"] == 1
    assert result["table_counts"]["life_events"] == 1
    assert result["table_counts"]["event_memories"] == 1
    assert source.read_bytes() == before

    with connect_readonly(output) as con:
        assert con.execute("SELECT content FROM memory_records WHERE memory_id='SYN-INTEGRATION-001'").fetchone()[0] == "Synthetic source archive record"
        assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []


def test_copy_compatible_archive_refuses_to_overwrite_existing_output(tmp_path: Path):
    source = tmp_path / "source.sqlite"
    output = tmp_path / "existing.sqlite"
    make_archive(source)
    output.write_text("preserve", encoding="utf-8")
    with pytest.raises(FileExistsError):
        copy_compatible_archive(source, output)
    assert output.read_text(encoding="utf-8") == "preserve"


def test_copy_compatible_archive_rejects_same_source_and_output(tmp_path: Path):
    source = tmp_path / "source.sqlite"
    make_archive(source)
    with pytest.raises(ValueError, match="different"):
        copy_compatible_archive(source, source)


def test_copy_compatible_archive_rejects_unknown_schema_without_output(tmp_path: Path):
    source = tmp_path / "unknown.sqlite"
    with sqlite3.connect(source) as con:
        con.execute("CREATE TABLE memory_records (memory_id TEXT)")
        con.execute("CREATE TABLE schema_version (version TEXT, applied_at TEXT)")
        con.execute("INSERT INTO schema_version(version,applied_at) VALUES ('0.9.9','now')")
    output = tmp_path / "copy.sqlite"
    with pytest.raises(ValueError, match="Unsupported source schema"):
        copy_compatible_archive(source, output)
    assert not output.exists()


def test_copy_compatible_archive_rejects_incomplete_schema(tmp_path: Path):
    source = tmp_path / "partial.sqlite"
    with sqlite3.connect(source) as con:
        con.execute("CREATE TABLE memory_records (memory_id TEXT, category TEXT)")
        con.execute("CREATE TABLE schema_version (version TEXT, applied_at TEXT)")
        con.execute("INSERT INTO schema_version(version,applied_at) VALUES ('0.2.0','now')")
    output = tmp_path / "copy.sqlite"
    with pytest.raises(ValueError, match="missing required tables or columns"):
        copy_compatible_archive(source, output)
    assert not output.exists()
