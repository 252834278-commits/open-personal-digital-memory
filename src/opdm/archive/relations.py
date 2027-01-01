"""People, life-event, and link management. Mutations preview by default."""
from contextlib import closing
from pathlib import Path
import json
import sqlite3


def _connect(db_path: str | Path) -> sqlite3.Connection:
    path = Path(db_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"Database not found: {path}")
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def _apply(con: sqlite3.Connection, sql: str, params: tuple, *, commit: bool,
           operation: str, target_type: str, target_id: str, reason: str) -> dict:
    if not commit:
        return {"dry_run": True, "operation": operation, "values": list(params)}
    with con:
        con.execute(sql, params)
        con.execute(
            "INSERT INTO change_log(actor,action,target_type,target_id,new_value_json,reason) VALUES(?,?,?,?,?,?)",
            ("opdm_relations", "create", target_type, target_id,
             json.dumps(params, ensure_ascii=False), reason)
        )
    return {"dry_run": False, "operation": operation, "values": list(params)}


def add_person(db_path: str | Path, person_id: str, name: str, relation: str,
               *, notes: str = "", privacy: str = "private", commit: bool = False) -> dict:
    if privacy not in {"normal", "private", "sensitive"}:
        raise ValueError("invalid privacy level")
    with closing(_connect(db_path)) as con:
        if con.execute("SELECT 1 FROM people WHERE person_id=?", (person_id,)).fetchone():
            raise ValueError(f"Person ID already exists: {person_id}")
        return _apply(con, "INSERT INTO people(person_id,display_name,relationship_type,notes,privacy_level) VALUES(?,?,?,?,?)",
                      (person_id, name, relation, notes, privacy), commit=commit,
                      operation="add-person", target_type="person", target_id=person_id, reason="Add person")


def add_event(db_path: str | Path, event_id: str, title: str, *, description: str = "",
              start: str | None = None, end: str | None = None, precision: str = "unknown",
              location: str = "", source_ref: str = "", commit: bool = False) -> dict:
    if precision not in {"exact_day", "month", "year", "life_stage", "unknown"}:
        raise ValueError("invalid date precision")
    with closing(_connect(db_path)) as con:
        if con.execute("SELECT 1 FROM life_events WHERE event_id=?", (event_id,)).fetchone():
            raise ValueError(f"Event ID already exists: {event_id}")
        return _apply(con,
            """INSERT INTO life_events(event_id,title,description,start_date,end_date,date_precision,location_text,source_ref)
               VALUES(?,?,?,?,?,?,?,?)""",
            (event_id,title,description,start,end,precision,location,source_ref), commit=commit,
            operation="add-event", target_type="life_event", target_id=event_id, reason="Add life event")


def link_person(db_path: str | Path, memory_id: str, person_id: str, *, role: str = "mentioned",
                commit: bool = False) -> dict:
    with closing(_connect(db_path)) as con:
        if not con.execute("SELECT 1 FROM memory_records WHERE memory_id=?", (memory_id,)).fetchone():
            raise ValueError(f"Memory not found: {memory_id}")
        if not con.execute("SELECT 1 FROM people WHERE person_id=?", (person_id,)).fetchone():
            raise ValueError(f"Person not found: {person_id}")
        if con.execute("SELECT 1 FROM memory_people WHERE memory_id=? AND person_id=? AND role_in_memory=?",
                       (memory_id,person_id,role)).fetchone():
            raise ValueError("person-memory link already exists")
        return _apply(con, "INSERT INTO memory_people(memory_id,person_id,role_in_memory) VALUES(?,?,?)",
                      (memory_id,person_id,role), commit=commit, operation="link-person",
                      target_type="memory_person_link", target_id=f"{memory_id}:{person_id}", reason="Link person to memory")


def link_event(db_path: str | Path, memory_id: str, event_id: str, *, commit: bool = False) -> dict:
    with closing(_connect(db_path)) as con:
        if not con.execute("SELECT 1 FROM memory_records WHERE memory_id=?", (memory_id,)).fetchone():
            raise ValueError(f"Memory not found: {memory_id}")
        if not con.execute("SELECT 1 FROM life_events WHERE event_id=?", (event_id,)).fetchone():
            raise ValueError(f"Event not found: {event_id}")
        if con.execute("SELECT 1 FROM event_memories WHERE event_id=? AND memory_id=?",
                       (event_id,memory_id)).fetchone():
            raise ValueError("event-memory link already exists")
        return _apply(con, "INSERT INTO event_memories(event_id,memory_id) VALUES(?,?)",
                      (event_id,memory_id), commit=commit, operation="link-event",
                      target_type="event_memory_link", target_id=f"{event_id}:{memory_id}", reason="Link event to memory")


def list_people(db_path: str | Path) -> list[dict]:
    with closing(_connect(db_path)) as con:
        return [dict(row) for row in con.execute("SELECT * FROM people ORDER BY person_id")]


def list_events(db_path: str | Path) -> list[dict]:
    with closing(_connect(db_path)) as con:
        return [dict(row) for row in con.execute("SELECT * FROM life_events ORDER BY COALESCE(start_date,'9999')")]
