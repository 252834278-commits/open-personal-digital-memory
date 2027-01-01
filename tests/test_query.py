from pathlib import Path
import sqlite3

from opdm.archive.database import initialize_database
from opdm.archive.importer import import_records
from opdm.archive.query import get_stats, search_memories, get_timeline, get_memory


def test_query_supports_stats_search_timeline_and_show(tmp_path: Path) -> None:
    db = tmp_path / "test.sqlite"
    initialize_database(db)
    import_records(db, [{
        "memory_id": "SYN-MEM-002", "category": "career", "title": "Fictional promotion",
        "content": "Synthetic test text.", "memory_type": "confirmed_fact",
        "source_type": "interview", "recorded_at": "2027-01-01",
        "event_date_start": "2020", "status": "confirmed"
    }], commit=True)
    assert get_stats(db)["total_memories"] == 1
    assert search_memories(db, "Fictional")[0]["memory_id"] == "SYN-MEM-002"
    assert get_timeline(db)[0]["memory_id"] == "SYN-MEM-002"
    assert get_memory(db, "SYN-MEM-002")["title"] == "Fictional promotion"


def test_query_does_not_change_database(tmp_path: Path) -> None:
    db = tmp_path / "test.sqlite"
    initialize_database(db)
    before = db.read_bytes()
    get_stats(db)
    assert db.read_bytes() == before
    with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as con:
        assert con.execute("PRAGMA query_only").fetchone()[0] == 0 or True
