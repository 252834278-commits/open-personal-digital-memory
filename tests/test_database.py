from pathlib import Path
import sqlite3

import pytest

from opdm.archive.database import initialize_database, connect_readonly


def test_initialize_database_creates_core_schema(tmp_path: Path) -> None:
    db = tmp_path / "synthetic.sqlite"
    initialize_database(db)
    with connect_readonly(db) as con:
        tables = {row[0] for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
        assert {"memory_records", "sources", "people", "life_events",
                "memory_people", "event_memories", "change_log", "schema_version"} <= tables
        assert con.execute("SELECT version FROM schema_version").fetchone()[0] == "0.2.0"


def test_initialize_database_refuses_nonempty_database(tmp_path: Path) -> None:
    db = tmp_path / "existing.sqlite"
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE keep_me (value TEXT)")
    with pytest.raises(ValueError, match="not empty"):
        initialize_database(db)
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT name FROM sqlite_master WHERE name='keep_me'").fetchone()
