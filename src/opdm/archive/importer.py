"""Conservative JSONL/list-to-SQLite importer. Dry-run is the default."""
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Iterable

ALLOWED_MEMORY_TYPES = {"confirmed_fact", "personal_opinion", "ai_observation", "needs_confirmation"}
ALLOWED_SOURCE_TYPES = {"interview", "weibo", "wechat_moments", "document", "user_correction", "other"}
ALLOWED_STATUSES = {"pending_review", "confirmed", "superseded", "rejected", "needs_clarification"}
ALLOWED_PRIVACY = {"normal", "private", "sensitive"}
REQUIRED_FIELDS = {"memory_id", "category", "title", "content", "memory_type", "source_type", "recorded_at"}


@dataclass(frozen=True)
class ImportResult:
    validated_records: int
    imported_records: int = 0
    dry_run: bool = True


def validate_record(row: dict, line_no: int = 1) -> dict:
    if not isinstance(row, dict):
        raise ValueError(f"line {line_no}: each JSONL line must be an object")
    missing = [key for key in sorted(REQUIRED_FIELDS) if row.get(key) in (None, "")]
    if missing:
        raise ValueError(f"line {line_no}: missing required field(s): {', '.join(missing)}")
    if row["memory_type"] not in ALLOWED_MEMORY_TYPES:
        raise ValueError(f"line {line_no}: invalid memory_type {row['memory_type']!r}")
    if row["source_type"] not in ALLOWED_SOURCE_TYPES:
        raise ValueError(f"line {line_no}: invalid source_type {row['source_type']!r}")
    status = row.get("status", "pending_review")
    if status not in ALLOWED_STATUSES:
        raise ValueError(f"line {line_no}: invalid status {status!r}")
    if row.get("privacy_level", "private") not in ALLOWED_PRIVACY:
        raise ValueError(f"line {line_no}: invalid privacy_level")
    confidence = row.get("confidence")
    if confidence is not None and not (isinstance(confidence, (int, float)) and 0 <= confidence <= 1):
        raise ValueError(f"line {line_no}: confidence must be between 0 and 1")
    if row["memory_type"] == "ai_observation" and status == "confirmed":
        raise ValueError(f"line {line_no}: AI observations cannot be imported as confirmed")
    return row


def _validate_batch(records: Iterable[dict]) -> list[dict]:
    rows = [validate_record(row, i) for i, row in enumerate(records, 1)]
    if not rows:
        raise ValueError("input contains no records")
    ids = [row["memory_id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("input contains duplicate memory_id values")
    return rows


def _check_database(con: sqlite3.Connection, rows: list[dict]) -> None:
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {"memory_records", "sources", "change_log"} <= tables:
        raise ValueError("database schema is missing required tables; initialize a new database first")
    existing = [mid for (mid,) in con.execute(
        "SELECT memory_id FROM memory_records WHERE memory_id IN (%s)" % ",".join("?" for _ in rows),
        [r["memory_id"] for r in rows]
    )]
    if existing:
        raise ValueError("memory ID already exists; refusing to overwrite: " + ", ".join(existing))


def import_records(db_path: str | Path, records: Iterable[dict], *, commit: bool = False) -> ImportResult:
    rows = _validate_batch(records)
    path = Path(db_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"Database not found: {path}")
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys = ON")
    try:
        _check_database(con, rows)
        if not commit:
            return ImportResult(validated_records=len(rows))
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with con:
            for row in rows:
                source_id = row.get("source_id") or f"SRC-{row['source_type'].upper()}-{row['memory_id']}"
                con.execute(
                    """INSERT OR IGNORE INTO sources
                    (source_id,source_type,source_name,source_uri,collected_at,collection_method,processing_location,notes)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    (source_id, row["source_type"], row.get("source_name", row["source_type"]),
                     row.get("source_uri"), row.get("collected_at", now),
                     row.get("collection_method", "manual_import"),
                     row.get("processing_location", "unknown"), row.get("source_notes"))
                )
                con.execute(
                    """INSERT INTO memory_records
                    (memory_id,category,subcategory,title,content,memory_type,source_type,source_ref,
                     source_context,event_date_start,event_date_end,recorded_at,last_confirmed_at,
                     valid_from,valid_until,status,is_current,privacy_level,confidence,
                     supersedes_memory_id,created_at,updated_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (row["memory_id"], row["category"], row.get("subcategory"), row["title"], row["content"],
                     row["memory_type"], row["source_type"], source_id, row.get("source_context"),
                     row.get("event_date_start"), row.get("event_date_end"), row["recorded_at"],
                     row.get("last_confirmed_at"), row.get("valid_from"), row.get("valid_until"),
                     row.get("status", "pending_review"), int(bool(row.get("is_current", True))),
                     row.get("privacy_level", "private"), row.get("confidence"),
                     row.get("supersedes_memory_id"), now, now)
                )
                con.execute(
                    """INSERT INTO change_log(actor,action,target_type,target_id,new_value_json,reason)
                    VALUES (?,?,?,?,?,?)""",
                    ("opdm_importer", "create", "memory_record", row["memory_id"],
                     json.dumps(row, ensure_ascii=False), "Imported from reviewed input")
                )
        return ImportResult(validated_records=len(rows), imported_records=len(rows), dry_run=False)
    finally:
        con.close()


def import_jsonl(db_path: str | Path, input_path: str | Path, *, commit: bool = False) -> ImportResult:
    source = Path(input_path).expanduser()
    if not source.is_file():
        raise FileNotFoundError(f"Input file not found: {source}")
    rows = []
    with source.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {line_no}: invalid JSON: {exc}") from exc
    return import_records(db_path, rows, commit=commit)
