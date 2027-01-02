"""Copy an existing compatible PDM archive into a new ATHENA database safely."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile

from opdm.archive.database import migrate_database

SUPPORTED_SOURCE_VERSIONS = {"0.2.0", "0.2.1"}

REQUIRED_COLUMNS = {
    "memory_records": {
        "memory_id", "category", "subcategory", "title", "content", "memory_type",
        "source_type", "source_ref", "source_context", "event_date_start",
        "event_date_end", "recorded_at", "last_confirmed_at", "valid_from",
        "valid_until", "status", "is_current", "privacy_level", "confidence",
        "supersedes_memory_id", "created_at", "updated_at",
    },
    "sources": {
        "source_id", "source_type", "source_name", "source_uri", "collected_at",
        "collection_method", "processing_location", "notes",
    },
    "people": {
        "person_id", "display_name", "relationship_type", "notes", "privacy_level",
        "created_at", "updated_at",
    },
    "memory_people": {"memory_id", "person_id", "role_in_memory"},
    "life_events": {
        "event_id", "title", "description", "start_date", "end_date",
        "date_precision", "location_text", "status", "source_ref", "created_at",
    },
    "event_memories": {"event_id", "memory_id"},
    "media_assets": {
        "media_id", "source_id", "source_post_id", "original_url", "local_path",
        "media_type", "download_status", "checksum_sha256", "notes",
    },
    "change_log": {
        "change_id", "changed_at", "actor", "action", "target_type", "target_id",
        "old_value_json", "new_value_json", "reason",
    },
    "schema_version": {"version", "applied_at"},
}


def _quote(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def _connect_readonly(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
    con.execute("PRAGMA foreign_keys=ON")
    return con


def _validate_source(con: sqlite3.Connection) -> tuple[str, dict[str, int]]:
    tables = {
        row[0] for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
    }
    if "schema_version" not in tables:
        raise ValueError("Source archive has no schema_version table")
    versions = [
        row[0] for row in con.execute(
            "SELECT version FROM schema_version ORDER BY applied_at,version"
        )
    ]
    if not versions:
        raise ValueError("Source archive has no recorded schema version")
    version = versions[-1]
    if version not in SUPPORTED_SOURCE_VERSIONS:
        raise ValueError(
            f"Unsupported source schema {version}; supported: {', '.join(sorted(SUPPORTED_SOURCE_VERSIONS))}"
        )
    missing_tables = set(REQUIRED_COLUMNS) - tables
    missing_columns = {}
    for table, required in REQUIRED_COLUMNS.items():
        if table not in tables:
            continue
        columns = {
            row["name"] for row in con.execute(f"PRAGMA table_info({_quote(table)})")
        }
        absent = required - columns
        if absent:
            missing_columns[table] = sorted(absent)
    if missing_tables or missing_columns:
        raise ValueError(
            "Archive missing required tables or columns: "
            + json.dumps(
                {"tables": sorted(missing_tables), "columns": missing_columns},
                ensure_ascii=False,
            )
        )
    integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        raise ValueError(f"Source SQLite integrity check failed: {integrity}")
    violations = con.execute("PRAGMA foreign_key_check").fetchall()
    if violations:
        raise ValueError(f"Source archive has {len(violations)} foreign-key violation(s)")
    counts = {
        table: con.execute(f"SELECT COUNT(*) FROM {_quote(table)}").fetchone()[0]
        for table in tables
    }
    return version, counts


def _table_digests(con: sqlite3.Connection) -> dict[str, str]:
    tables = [
        row[0] for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name != 'schema_version' ORDER BY name"
        )
    ]
    digests = {}
    for table in tables:
        columns = [
            row["name"] for row in con.execute(f"PRAGMA table_info({_quote(table)})")
        ]
        digest = hashlib.sha256()
        if not columns:
            digests[table] = digest.hexdigest()
            continue
        projection = ",".join(_quote(column) for column in columns)
        ordering = ",".join(_quote(column) for column in columns)
        for row in con.execute(
            f"SELECT {projection} FROM {_quote(table)} ORDER BY {ordering}"
        ):
            normalized = [
                {"blob_hex": value.hex()} if isinstance(value, bytes) else value
                for value in tuple(row)
            ]
            digest.update(json.dumps(normalized, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
            digest.update(b"\n")
        digests[table] = digest.hexdigest()
    return digests


def copy_compatible_archive(source_path: str | Path, output_path: str | Path) -> dict:
    """Create a verified, migrated copy; the source archive is always opened read-only."""
    source = Path(source_path).expanduser().resolve()
    output = Path(output_path).expanduser().resolve()
    if source == output:
        raise ValueError("Source and output paths must be different")
    if not source.is_file():
        raise FileNotFoundError(f"Source archive not found: {source}")
    if output.exists():
        raise FileExistsError(f"Output already exists; refusing to overwrite: {output}")

    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=".athena-integration-", suffix=".sqlite", dir=output.parent)
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        with _connect_readonly(source) as source_con:
            source_version, source_counts = _validate_source(source_con)
            source_digests = _table_digests(source_con)
            destination_con = sqlite3.connect(temporary)
            try:
                source_con.backup(destination_con)
            finally:
                destination_con.close()

        copied_version = source_version
        if source_version == "0.2.0":
            migration = migrate_database(temporary)
            copied_version = migration["to_version"]

        with _connect_readonly(temporary) as copied_con:
            integrity = copied_con.execute("PRAGMA integrity_check").fetchone()[0]
            violations = copied_con.execute("PRAGMA foreign_key_check").fetchall()
            if integrity != "ok" or violations:
                raise ValueError("Copied archive failed integrity or foreign-key validation")
            copied_digests = _table_digests(copied_con)
            if copied_digests != source_digests:
                raise ValueError("Copied archive row-level digest mismatch; output was not published")
            output_counts = {
                table: copied_con.execute(f"SELECT COUNT(*) FROM {_quote(table)}").fetchone()[0]
                for table in source_counts
            }
            comparable_source_counts = {
                key: value for key, value in source_counts.items() if key != "schema_version"
            }
            comparable_output_counts = {
                key: value for key, value in output_counts.items() if key != "schema_version"
            }
            if comparable_output_counts != comparable_source_counts:
                raise ValueError("Copied archive table counts differ from source")

        # Hard-link publication is atomic and fails rather than overwriting an existing path.
        os.link(temporary, output)
        return {
            "source_path": str(source),
            "output_path": str(output),
            "source_schema_version": source_version,
            "output_schema_version": copied_version,
            "table_counts": output_counts,
            "integrity": integrity,
            "foreign_key_violations": 0,
            "row_digests_match": True,
            "source_modified": False,
            "migration": "copy_then_forward_migrate",
        }
    finally:
        temporary.unlink(missing_ok=True)
