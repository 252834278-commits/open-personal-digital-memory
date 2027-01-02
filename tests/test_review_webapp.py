import json
from pathlib import Path
from threading import Thread
from urllib.request import Request, urlopen

from opdm.archive.database import initialize_database, connect_readonly
from opdm.archive.importer import import_records
from opdm.webapp import create_server


def test_review_queue_and_confirm_endpoint(tmp_path: Path):
    db = tmp_path / "review-web.sqlite"
    initialize_database(db)
    import_records(db, [{
        "memory_id": "SYN-REVIEW-WEB-001", "category": "career",
        "title": "Synthetic candidate", "content": "Synthetic review content",
        "memory_type": "needs_confirmation", "source_type": "interview",
        "recorded_at": "2027-01-01", "status": "pending_review"
    }], commit=True)
    server = create_server(str(db), str(tmp_path / "chat.json"), port=0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        with urlopen(base + "/api/review-queue") as response:
            queue = json.loads(response.read())
        assert queue[0]["memory_id"] == "SYN-REVIEW-WEB-001"

        request = Request(
            base + "/api/review",
            data=json.dumps({
                "memory_id": "SYN-REVIEW-WEB-001",
                "decision": "confirm",
                "expected_status": "pending_review",
                "memory_type": "confirmed_fact",
                "reason": "Synthetic explicit user review",
            }).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            result = json.loads(response.read())
        assert result["status"] == "confirmed"
        with connect_readonly(db) as con:
            row = con.execute(
                "SELECT status,memory_type FROM memory_records WHERE memory_id='SYN-REVIEW-WEB-001'"
            ).fetchone()
        assert tuple(row) == ("confirmed", "confirmed_fact")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_review_endpoint_rejects_ai_observation_confirmation(tmp_path: Path):
    db = tmp_path / "review-web.sqlite"
    initialize_database(db)
    import_records(db, [{
        "memory_id": "SYN-REVIEW-WEB-002", "category": "personality",
        "title": "Synthetic AI observation", "content": "Synthetic observation",
        "memory_type": "ai_observation", "source_type": "other",
        "recorded_at": "2027-01-01", "status": "pending_review"
    }], commit=True)
    server = create_server(str(db), str(tmp_path / "chat.json"), port=0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        request = Request(
            f"http://127.0.0.1:{server.server_port}/api/review",
            data=json.dumps({
                "memory_id": "SYN-REVIEW-WEB-002",
                "decision": "confirm",
                "expected_status": "pending_review",
                "memory_type": "confirmed_fact",
            }).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        from urllib.error import HTTPError
        try:
            urlopen(request)
        except HTTPError as exc:
            assert exc.code == 400
        else:
            raise AssertionError("AI observation confirmation must be rejected")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
