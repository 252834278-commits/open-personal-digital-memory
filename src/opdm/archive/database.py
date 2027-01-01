"""SQLite database helpers for local ATHENA archives."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3
from contextlib import closing
from importlib.resources import files
from typing import Iterator


def initialize_database(db_path: str | Path) -> Path:
    """Initialize a new/empty database. Refuses to alter a database with tables."""
    path = Path(db_path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as con:
        existing = {
            row[0] for row in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        if existing:
            raise ValueError(f"Database is not empty; refusing initialization: {', '.join(sorted(existing))}")
        schema = files("opdm.archive").joinpath("schema.sql").read_text(encoding="utf-8")
        con.executescript(schema)
        con.execute("PRAGMA foreign_keys = ON")
    return path


@contextmanager
def connect_readonly(db_path: str | Path) -> Iterator[sqlite3.Connection]:
    """Yield an existing database in SQLite read-only/query-only mode and always close it."""
    path = Path(db_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Database not found: {path}")
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only = ON")
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
    finally:
        con.close()
