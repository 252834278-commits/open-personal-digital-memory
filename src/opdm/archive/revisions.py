"""Append-only memory revisions and conservative potential-conflict discovery."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

from opdm.archive.database import connect_readonly

EDITABLE_FIELDS = {
    "category", "subcategory", "title", "content", "event_date_start",
    "event_date_end", "source_context", "valid_from", "valid_until",
    "privacy_level", "confidence",
}
ALLOWED_MEMORY_TYPES = {
    "confirmed_fact", "personal_opinion", "ai_observation", "needs_confirmation"
}
ALLOWED_PRIVACY = {"normal", "private", "sensitive"}


def revise_memory(
    db_path: str | Path,
    memory_id: str,
    *,
    revision_id: str,
    changes: dict,
    expected_updated_at: str | None = None,
    reason: str | None = None,
    actor: str = "user",
) -> dict:
    """Create a pending new version and supersede the old row in one transaction."""
    if not memory_id.strip() or not revision_id.strip():
        raise ValueError("memory_id and revision_id are required")
    if not isinstance(changes, dict) or not changes:
        raise ValueError("At least one field change is required")
    unknown = set(changes) - EDITABLE_FIELDS
    if unknown:
        raise ValueError("Field(s) are not editable: " + ", ".join(sorted(unknown)))
    if not actor.strip():
        raise ValueError("actor is required")
    if "title" in changes and (not isinstance(changes["title"], str) or not changes["title"].strip()):
        raise ValueError("title cannot be empty")
    if "content" in changes and (not isinstance(changes["content"], str) or not changes["content"].strip()):
        raise ValueError("content cannot be empty")
    if "category" in changes and (not isinstance(changes["category"], str) or not changes["category"].strip()):
        raise ValueError("category cannot be empty")
    if "privacy_level" in changes and changes["privacy_level"] not in ALLOWED_PRIVACY:
        raise ValueError("invalid privacy_level")
    if "confidence" in changes:
        value = changes["confidence"]
        if value is not None and not (isinstance(value, (int, float)) and 0 <= value <= 1):
            raise ValueError("confidence must be between 0 and 1")

    path = Path(db_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"Database not found: {path}")
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute(
            "SELECT * FROM memory_records WHERE memory_id=?", (memory_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"Memory not found: {memory_id}")
        old = dict(row)
        if not old["is_current"] or old["status"] in {"superseded", "rejected"}:
            raise ValueError("Only current, non-rejected memories can be revised")
        if expected_updated_at is not None and old["updated_at"] != expected_updated_at:
            raise ValueError("Stale revision: memory changed since it was loaded")
        if con.execute(
            "SELECT 1 FROM memory_records WHERE memory_id=?", (revision_id,)
        ).fetchone():
            raise ValueError(f"Revision ID already exists: {revision_id}")

        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        revised = dict(old)
        revised.update(changes)
        revised.update({
            "memory_id": revision_id,
            "memory_type": "needs_confirmation",
            "status": "pending_review",
            "is_current": 1,
            "last_confirmed_at": None,
            "supersedes_memory_id": memory_id,
            "created_at": now,
            "updated_at": now,
        })

        con.execute(
            """UPDATE memory_records
               SET status='superseded',is_current=0,updated_at=CURRENT_TIMESTAMP
               WHERE memory_id=? AND is_current=1""",
            (memory_id,),
        )
        columns = [
            "memory_id", "category", "subcategory", "title", "content", "memory_type",
            "source_type", "source_ref", "source_context", "event_date_start",
            "event_date_end", "recorded_at", "last_confirmed_at", "valid_from",
            "valid_until", "status", "is_current", "privacy_level", "confidence",
            "supersedes_memory_id", "created_at", "updated_at",
        ]
        con.execute(
            f"INSERT INTO memory_records ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
            [revised.get(column) for column in columns],
        )
        con.execute(
            """INSERT INTO change_log
               (actor,action,target_type,target_id,old_value_json,new_value_json,reason)
               VALUES (?,?,?,?,?,?,?)""",
            (actor, "revise_supersede", "memory_record", memory_id,
             json.dumps(old, ensure_ascii=False, default=str),
             json.dumps({"new_memory_id": revision_id, "record": revised}, ensure_ascii=False, default=str),
             reason),
        )
        con.execute(
            """INSERT INTO change_log
               (actor,action,target_type,target_id,old_value_json,new_value_json,reason)
               VALUES (?,?,?,?,?,?,?)""",
            (actor, "revise_create", "memory_record", revision_id,
             None, json.dumps(revised, ensure_ascii=False, default=str), reason),
        )
        con.commit()
        return {
            "old_memory_id": memory_id,
            "new_memory_id": revision_id,
            "old_status": "superseded",
            "new_status": "pending_review",
            "new_memory_type": "needs_confirmation",
            "updated_at": now,
        }
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def list_potential_conflicts(db_path: str | Path, *, limit: int = 200) -> list[dict]:
    """Find same-category records with overlapping known date ranges for human comparison.

    This is deliberately a candidate generator, not a contradiction detector.
    It does not infer that two statements disagree.
    """
    if not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000")
    with connect_readonly(db_path) as con:
        rows = con.execute(
            """SELECT memory_id,category,title,content,memory_type,source_type,source_ref,
                      source_context,event_date_start,event_date_end,recorded_at,status
               FROM memory_records
               WHERE status='confirmed' AND is_current=1
                 AND event_date_start IS NOT NULL
               ORDER BY category,event_date_start,memory_id
               LIMIT 500"""
        ).fetchall()
    records = [dict(row) for row in rows]
    pairs = []
    for index, left in enumerate(records):
        left_end = left.get("event_date_end") or left["event_date_start"]
        for right in records[index + 1:]:
            if right["category"] != left["category"]:
                if right["category"] > left["category"]:
                    break
                continue
            right_end = right.get("event_date_end") or right["event_date_start"]
            if left["event_date_start"] <= right_end and right["event_date_start"] <= left_end:
                pairs.append({
                    "left": left,
                    "right": right,
                    "assessment": "requires_human_comparison",
                    "notice": "Potential overlap only; this is not a confirmed contradiction.",
                })
                if len(pairs) >= limit:
                    return pairs
    return pairs
