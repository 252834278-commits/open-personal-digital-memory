from pathlib import Path
import sqlite3

from opdm.archive.compat import inspect_archive


def make_legacy_archive(path: Path):
    with sqlite3.connect(path) as con:
        con.executescript("""
        CREATE TABLE memory_records (
            memory_id TEXT PRIMARY KEY,
            category TEXT,
            title TEXT,
            content TEXT,
            memory_type TEXT,
            source_type TEXT,
            recorded_at TEXT,
            status TEXT
        );
        CREATE TABLE sources (source_id TEXT PRIMARY KEY, source_type TEXT, source_name TEXT);
        CREATE TABLE people (person_id TEXT PRIMARY KEY, display_name TEXT);
        CREATE TABLE life_events (event_id TEXT PRIMARY KEY, title TEXT);
        INSERT INTO memory_records VALUES
          ('SYN-LEGACY-001','career','Role change','Synthetic content','confirmed_fact','interview','2021','confirmed');
        INSERT INTO sources VALUES ('SYN-SOURCE-001','interview','Synthetic interview');
        """)


def test_inspect_legacy_archive_is_read_only_and_reports_mapping(tmp_path: Path):
    db = tmp_path / "legacy.sqlite"
    make_legacy_archive(db)
    before = db.read_bytes()
    report = inspect_archive(db)
    assert report["database"]["memory_records"] == 1
    assert report["compatibility"]["memory_records"]["status"] == "compatible"
    assert "memory_id" in report["compatibility"]["memory_records"]["mapped_fields"]
    assert report["compatibility"]["sources"]["status"] == "compatible"
    assert report["compatibility"]["people"]["status"] == "missing_table"
    assert report["migration_policy"] == "inspect_only_no_data_changes"
    assert db.read_bytes() == before


def test_inspect_archive_recommends_review_for_missing_required_fields(tmp_path: Path):
    db = tmp_path / "partial.sqlite"
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE memory_records (memory_id TEXT, title TEXT)")
    report = inspect_archive(db)
    assert report["compatibility"]["memory_records"]["status"] == "needs_mapping"
    assert "category" in report["compatibility"]["memory_records"]["missing_fields"]


def test_inspect_archive_rejects_missing_file(tmp_path: Path):
    import pytest
    with pytest.raises(FileNotFoundError):
        inspect_archive(tmp_path / "missing.sqlite")
