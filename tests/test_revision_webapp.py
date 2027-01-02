import json
from pathlib import Path
from threading import Thread
from urllib.request import Request, urlopen

from opdm.archive.database import initialize_database, connect_readonly
from opdm.archive.importer import import_records
from opdm.webapp import create_server


def test_web_revision_creates_new_pending_version_and_preserves_old(tmp_path: Path):
    db = tmp_path / "revision-web.sqlite"
    initialize_database(db)
    import_records(db, [{
        "memory_id": "SYN-WEB-REV-001", "category": "career",
        "title": "Original", "content": "Synthetic original",
        "memory_type": "confirmed_fact", "source_type": "interview",
        "recorded_at": "2027-01-01", "status": "confirmed"
    }], commit=True)
    server = create_server(str(db), str(tmp_path / "chat.json"), port=0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        request = Request(
            f"http://127.0.0.1:{server.server_port}/api/revise",
            data=json.dumps({
                "memory_id": "SYN-WEB-REV-001",
                "changes": {"content": "Synthetic revised content"},
                "reason": "Synthetic correction",
            }).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            result = json.loads(response.read())
        assert result["new_status"] == "pending_review"
        with connect_readonly(db) as con:
            old = con.execute(
                "SELECT status,is_current,content FROM memory_records WHERE memory_id='SYN-WEB-REV-001'"
            ).fetchone()
            new = con.execute(
                "SELECT status,is_current,content,supersedes_memory_id FROM memory_records WHERE memory_id=?",
                (result["new_memory_id"],)
            ).fetchone()
        assert tuple(old) == ("superseded", 0, "Synthetic original")
        assert new["status"] == "pending_review"
        assert new["is_current"] == 1
        assert new["content"] == "Synthetic revised content"
        assert new["supersedes_memory_id"] == "SYN-WEB-REV-001"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_web_conflicts_endpoint_returns_candidate_list(tmp_path: Path):
    db = tmp_path / "conflicts-web.sqlite"
    initialize_database(db)
    import_records(db, [
        {
            "memory_id": "SYN-WEB-CON-001", "category": "career",
            "title": "First", "content": "Synthetic first event",
            "memory_type": "confirmed_fact", "source_type": "interview",
            "event_date_start": "2020", "recorded_at": "2027-01-01", "status": "confirmed"
        },
        {
            "memory_id": "SYN-WEB-CON-002", "category": "career",
            "title": "Second", "content": "Synthetic second event",
            "memory_type": "personal_opinion", "source_type": "document",
            "event_date_start": "2020", "recorded_at": "2027-01-02", "status": "confirmed"
        },
    ], commit=True)
    server = create_server(str(db), str(tmp_path / "chat.json"), port=0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with urlopen(f"http://127.0.0.1:{server.server_port}/api/conflicts") as response:
            pairs = json.loads(response.read())
        assert len(pairs) == 1
        assert pairs[0]["assessment"] == "requires_human_comparison"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
