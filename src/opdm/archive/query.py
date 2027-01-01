"""Read-only query functions for an ATHENA archive."""
from pathlib import Path
from .database import connect_readonly


def get_stats(db_path: str | Path) -> dict:
    with connect_readonly(db_path) as con:
        total = con.execute("SELECT COUNT(*) FROM memory_records").fetchone()[0]
        return {
            "total_memories": total,
            "by_status": [dict(r) for r in con.execute(
                "SELECT status,COUNT(*) AS count FROM memory_records GROUP BY status ORDER BY status"
            )],
            "by_category": [dict(r) for r in con.execute(
                "SELECT category,COUNT(*) AS count FROM memory_records GROUP BY category ORDER BY category"
            )],
        }


def search_memories(db_path: str | Path, keyword: str, *, category: str | None = None,
                    status: str | None = None, limit: int = 20) -> list[dict]:
    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")
    clauses = ["(title LIKE ? OR content LIKE ? OR COALESCE(source_context,'') LIKE ?)"]
    pattern = f"%{keyword}%"
    params: list[object] = [pattern, pattern, pattern]
    if category:
        clauses.append("category=?")
        params.append(category)
    if status:
        clauses.append("status=?")
        params.append(status)
    params.append(limit)
    with connect_readonly(db_path) as con:
        return [dict(r) for r in con.execute(
            """SELECT memory_id,category,title,content,memory_type,source_type,source_ref,
                      source_context,event_date_start,event_date_end,recorded_at,
                      last_confirmed_at,status,privacy_level
               FROM memory_records WHERE """ + " AND ".join(clauses) +
            " ORDER BY COALESCE(event_date_start,recorded_at) DESC LIMIT ?", params
        )]


def get_timeline(db_path: str | Path, *, from_date: str | None = None,
                 to_date: str | None = None, limit: int = 100) -> list[dict]:
    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")
    clauses = ["event_date_start IS NOT NULL"]
    params: list[object] = []
    if from_date:
        clauses.append("event_date_start>=?")
        params.append(from_date)
    if to_date:
        clauses.append("event_date_start<=?")
        params.append(to_date)
    params.append(limit)
    with connect_readonly(db_path) as con:
        return [dict(r) for r in con.execute(
            """SELECT memory_id,event_date_start,event_date_end,title,category,memory_type,status,source_type
               FROM memory_records WHERE """ + " AND ".join(clauses) +
            " ORDER BY event_date_start ASC LIMIT ?", params
        )]


def get_memory(db_path: str | Path, memory_id: str) -> dict | None:
    with connect_readonly(db_path) as con:
        row = con.execute("SELECT * FROM memory_records WHERE memory_id=?", (memory_id,)).fetchone()
        return dict(row) if row else None
