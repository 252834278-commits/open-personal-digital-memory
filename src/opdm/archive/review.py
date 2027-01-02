"""Auditable human review operations for pending ATHENA memories."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

from opdm.archive.database import connect_readonly

REVIEWABLE_STATUSES = {"pending_review", "needs_clarification"}
DECISIONS = {"confirm", "reject", "clarify"}
CONFIRMABLE_TYPES = {"confirmed_fact", "personal_opinion"}


def list_review_queue(db_path: str | Path, *, limit: int = 200) -> list[dict]:
    if not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000")
    with connect_readonly(db_path) as con:
        rows = con.execute(
            """SELECT memory_id,category,subcategory,title,content,memory_type,source_type,
                      source_ref,source_context,event_date_start,event_date_end,recorded_at,
                      status,privacy_level,confidence,updated_at
               FROM memory_records
               WHERE status IN ('pending_review','needs_clarification')
               ORDER BY CASE status WHEN 'needs_clarification' THEN 0 ELSE 1 END,
                        recorded_at ASC,memory_id ASC
               LIMIT ?""",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]


def review_memory(
    db_path: str | Path,
    memory_id: str,
    *,
    decision: str,
    expected_status: str,
    memory_type: str | None = None,
    reason: str | None = None,
    actor: str = "user",
) -> dict:
    if decision not in DECISIONS:
        raise ValueError("decision must be confirm, reject, or clarify")
    if expected_status not in REVIEWABLE_STATUSES:
        raise ValueError("expected_status must be pending_review or needs_clarification")
    if decision == "confirm" and memory_type not in CONFIRMABLE_TYPES:
        raise ValueError("Confirm requires explicitly choosing confirmed_fact or personal_opinion")
    if decision != "confirm" and memory_type is not None:
        raise ValueError("memory_type can only be supplied when confirming")
    if not memory_id.strip():
        raise ValueError("memory_id is required")
    if not actor.strip():
        raise ValueError("actor is required")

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
        if old["status"] != expected_status:
            raise ValueError(
                f"Stale review: expected status {expected_status}, current status is {old['status']}"
            )
        if old["status"] not in REVIEWABLE_STATUSES:
            raise ValueError("Memory is not in a reviewable status")
        if decision == "confirm" and old["memory_type"] == "ai_observation":
            raise ValueError("AI observations cannot be confirmed as user facts or opinions")
        new_status = {
            "confirm": "confirmed",
            "reject": "rejected",
            "clarify": "needs_clarification",
        }[decision]
        new_type = memory_type if decision == "confirm" else old["memory_type"]
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        con.execute(
            """UPDATE memory_records
               SET status=?,memory_type=?,last_confirmed_at=?,
                   updated_at=CURRENT_TIMESTAMP
               WHERE memory_id=? AND status=?""",
            (
                new_status,
                new_type,
                now if decision == "confirm" else old["last_confirmed_at"],
                memory_id,
                expected_status,
            ),
        )
        new = dict(old)
        new["status"] = new_status
        new["memory_type"] = new_type
        if decision == "confirm":
            new["last_confirmed_at"] = now
        new["updated_at"] = now
        con.execute(
            """INSERT INTO change_log
               (actor,action,target_type,target_id,old_value_json,new_value_json,reason)
               VALUES (?,?,?,?,?,?,?)""",
            (
                actor,
                "review_" + decision,
                "memory_record",
                memory_id,
                json.dumps(old, ensure_ascii=False, default=str),
                json.dumps(new, ensure_ascii=False, default=str),
                reason,
            ),
        )
        con.commit()
        return {
            "memory_id": memory_id,
            "decision": decision,
            "status": new_status,
            "memory_type": new_type,
            "updated_at": now,
        }
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
