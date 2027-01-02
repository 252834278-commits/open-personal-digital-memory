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
    assert report["compatibility"]["people"]["status"] == "compatible"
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


def test_inspect_archive_reports_copy_integration_compatibility(tmp_path: Path):
    from opdm.archive.database import initialize_database
    db = tmp_path / "native-v020.sqlite"
    initialize_database(db)
    report = inspect_archive(db)
    assert report["copy_integration"]["status"] == "compatible"
    assert report["copy_integration"]["copy_then_migrate_supported"] is True
    assert report["database"]["schema_versions"] == ["0.2.0"]


def test_inspect_archive_marks_unsupported_schema_for_manual_mapping(tmp_path: Path):
    db = tmp_path / "unsupported.sqlite"
    with sqlite3.connect(db) as con:
        con.executescript("""
        CREATE TABLE memory_records (
          memory_id TEXT, category TEXT, title TEXT, content TEXT,
          memory_type TEXT, source_type TEXT, recorded_at TEXT, status TEXT
        );
        CREATE TABLE schema_version (version TEXT, applied_at TEXT);
        INSERT INTO schema_version VALUES ('0.9.9','now');
        """)
    report = inspect_archive(db)
    assert report["copy_integration"]["status"] == "needs_mapping_or_repair"
    assert report["copy_integration"]["unsupported_schema_versions"] == ["0.9.9"]
