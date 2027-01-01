from pathlib import Path
import sqlite3

import pytest

from opdm.archive.database import initialize_database, get_schema_version, migrate_database


def test_migrate_database_applies_known_upgrade_once(tmp_path: Path) -> None:
    db = tmp_path / "migration.sqlite"
    initialize_database(db)
    assert get_schema_version(db) == "0.2.0"
    result = migrate_database(db)
    assert result["from_version"] == "0.2.0"
    assert result["to_version"] == "0.2.1"
    assert get_schema_version(db) == "0.2.1"
    with sqlite3.connect(db) as con:
        indexes = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    assert "idx_sources_type_collected" in indexes
    assert migrate_database(db)["applied"] == []


def test_migration_refuses_unknown_newer_schema(tmp_path: Path) -> None:
    db = tmp_path / "future.sqlite"
    initialize_database(db)
    with sqlite3.connect(db) as con:
        con.execute("UPDATE schema_version SET version='99.0.0'")
    with pytest.raises(ValueError, match="newer"):
        migrate_database(db)


def test_migration_does_not_create_missing_database(tmp_path: Path) -> None:
    db = tmp_path / "missing.sqlite"
    with pytest.raises(FileNotFoundError):
        migrate_database(db)
    assert not db.exists()
