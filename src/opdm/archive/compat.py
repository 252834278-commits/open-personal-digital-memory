"""Read-only compatibility inspection for existing local memory archives."""
from __future__ import annotations

from pathlib import Path
import sqlite3
from urllib.parse import quote
from opdm.archive.integration import REQUIRED_COLUMNS, SUPPORTED_SOURCE_VERSIONS

TABLE_REQUIREMENTS = {
    "memory_records": {
        "required": {
            "memory_id", "category", "title", "content", "memory_type",
            "source_type", "recorded_at", "status",
        },
        "recommended": {
            "source_ref", "source_context", "event_date_start", "event_date_end",
            "is_current", "privacy_level", "supersedes_memory_id", "updated_at",
        },
    },
    "sources": {
        "required": {"source_id", "source_type", "source_name"},
        "recommended": {"source_uri", "collected_at", "collection_method", "processing_location", "notes"},
    },
    "people": {
        "required": {"person_id", "display_name"},
        "recommended": {"relationship_type", "notes", "privacy_level"},
    },
    "life_events": {
        "required": {"event_id", "title"},
        "recommended": {"description", "start_date", "end_date", "date_precision", "location_text", "source_ref"},
    },
    "change_log": {
        "required": {"change_id", "changed_at", "actor", "action", "target_type", "target_id"},
        "recommended": {"old_value_json", "new_value_json", "reason"},
    },
}


def inspect_archive(db_path: str | Path) -> dict:
    """Inspect table/column compatibility and integrity without changing the archive."""
    path = Path(db_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Archive not found: {path}")
    uri = "file:" + quote(path.as_posix(), safe="/:") + "?mode=ro"
    try:
        con = sqlite3.connect(uri, uri=True)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA query_only=ON")
        try:
            tables = {
                row["name"] for row in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                )
            }
            compatibility = {}
            counts = {}
            for table, requirements in TABLE_REQUIREMENTS.items():
                if table not in tables:
                    compatibility[table] = {
                        "status": "missing_table",
                        "mapped_fields": [],
                        "missing_fields": sorted(requirements["required"]),
                        "recommended_fields_missing": sorted(requirements["recommended"]),
                    }
                    continue
                columns = {
                    row["name"] for row in con.execute(f'PRAGMA table_info("{table}")')
                }
                required_missing = requirements["required"] - columns
                recommended_missing = requirements["recommended"] - columns
                compatibility[table] = {
                    "status": "needs_mapping" if required_missing else "compatible",
                    "mapped_fields": sorted(requirements["required"] & columns),
                    "missing_fields": sorted(required_missing),
                    "recommended_fields_missing": sorted(recommended_missing),
                }
                counts[table] = con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]

            integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
            foreign_key_violations = len(con.execute("PRAGMA foreign_key_check").fetchall())
            if "schema_version" in tables:
                versions = [
                    row[0] for row in con.execute(
                        "SELECT version FROM schema_version ORDER BY applied_at"
                    )
                ]
            else:
                versions = []
            missing_integration_tables = sorted(set(REQUIRED_COLUMNS) - tables)
            missing_integration_columns = {}
            for table, required in REQUIRED_COLUMNS.items():
                if table not in tables:
                    continue
                actual = {
                    row["name"] for row in con.execute(f'PRAGMA table_info("{table}")')
                }
                missing = sorted(required - actual)
                if missing:
                    missing_integration_columns[table] = missing
            unsupported_schema_versions = sorted(set(versions) - SUPPORTED_SOURCE_VERSIONS)
            integration_compatible = (
                not missing_integration_tables
                and not missing_integration_columns
                and bool(versions)
                and not unsupported_schema_versions
                and integrity == "ok"
                and foreign_key_violations == 0
            )
            memory_count = counts.get("memory_records")
            return {
                "archive_path": str(path),
                "migration_policy": "inspect_only_no_data_changes",
                "database": {
                    "tables": sorted(tables),
                    "memory_records": memory_count,
                    "table_counts": counts,
                    "schema_versions": versions,
                    "integrity": integrity,
                    "foreign_key_violations": foreign_key_violations,
                },
                "compatibility": compatibility,
                "copy_integration": {
                    "status": "compatible" if integration_compatible else "needs_mapping_or_repair",
                    "required_tables_missing": missing_integration_tables,
                    "required_columns_missing": missing_integration_columns,
                    "schema_versions": versions,
                    "unsupported_schema_versions": unsupported_schema_versions,
                    "copy_then_migrate_supported": integration_compatible,
                },
                "overall_status": (
                    "ready_for_mapping"
                    if compatibility["memory_records"]["status"] == "compatible"
                    and integrity == "ok"
                    and foreign_key_violations == 0
                    else "needs_manual_mapping_or_repair"
                ),
                "next_step": (
                    "Export a redacted schema/column report and build an explicit field mapping. "
                    "No import or migration has been performed."
                ),
            }
        finally:
            con.close()
    except sqlite3.DatabaseError as exc:
        raise ValueError(f"Unable to inspect SQLite archive: {exc}") from exc
