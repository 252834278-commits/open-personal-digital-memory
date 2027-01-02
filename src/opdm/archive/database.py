"""SQLite database helpers and explicit schema migrations for ATHENA."""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
from importlib.resources import files
from typing import Iterator

CURRENT_SCHEMA_VERSION = "0.2.1"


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


def get_schema_version(db_path: str | Path) -> str:
    with connect_readonly(db_path) as con:
        tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "schema_version" not in tables:
            raise ValueError("Database has no schema_version table")
        row = con.execute("SELECT version FROM schema_version ORDER BY applied_at DESC, version DESC LIMIT 1").fetchone()
        if row is None:
            raise ValueError("Database has no recorded schema version")
        return str(row["version"])


def _version_tuple(value: str) -> tuple[int, ...]:
    try:
        return tuple(int(part) for part in value.split("."))
    except ValueError as exc:
        raise ValueError(f"Invalid schema version: {value}") from exc


def migrate_database(db_path: str | Path) -> dict:
    """Apply known forward-only migrations. Never creates or overwrites a database."""
    path = Path(db_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"Database not found: {path}")
    current = get_schema_version(path)
    if _version_tuple(current) > _version_tuple(CURRENT_SCHEMA_VERSION):
        raise ValueError(f"Database schema {current} is newer than supported {CURRENT_SCHEMA_VERSION}")
    if _version_tuple(current) < (0, 2, 0):
        raise ValueError(f"Unsupported old schema version: {current}")

    applied = []
    if _version_tuple(current) < (0, 2, 1):
        with closing(sqlite3.connect(path)) as con:
            con.execute("PRAGMA foreign_keys = ON")
            try:
                con.execute("BEGIN IMMEDIATE")
                con.execute("CREATE INDEX IF NOT EXISTS idx_sources_type_collected ON sources(source_type, collected_at)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_people_relationship ON people(relationship_type)")
                con.execute("INSERT INTO schema_version(version) VALUES ('0.2.1')")
                con.commit()
                applied.append("0.2.1")
            except Exception:
                con.rollback()
                raise
    return {"from_version": current, "to_version": get_schema_version(path), "applied": applied}
