import json
from pathlib import Path
from threading import Thread
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from opdm.archive.database import initialize_database
from opdm.archive.importer import import_records
from opdm.webapp import create_server


def start_server(tmp_path: Path):
    db = tmp_path / "features.sqlite"
    initialize_database(db)
    import_records(db, [
        {
            "memory_id": "SYN-WEB-COG-001", "category": "career", "title": "Career A",
            "content": "Synthetic career event A", "memory_type": "confirmed_fact",
            "source_type": "interview", "recorded_at": "2027-01-01", "status": "confirmed"
        },
        {
            "memory_id": "SYN-WEB-COG-002", "category": "career", "title": "Career B",
            "content": "Synthetic career event B", "memory_type": "personal_opinion",
            "source_type": "interview", "recorded_at": "2027-01-01", "status": "confirmed"
        },
    ], commit=True)
    server = create_server(str(db), str(tmp_path / "chat.json"), port=0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def post_json(base: str, path: str, payload: dict):
    request = Request(base + path, data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"}, method="POST")
    return urlopen(request)


def test_web_interview_progress_next_and_answer(tmp_path: Path):
    server, thread = start_server(tmp_path)
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        with urlopen(base + "/api/interview/progress") as response:
            progress = json.loads(response.read())
        assert progress["total_dimensions"] == 9
        with urlopen(base + "/api/interview/next") as response:
            question = json.loads(response.read())
        with post_json(base, "/api/interview/answer", {
            "dimension_id": question["dimension_id"],
            "question_id": question["question_id"],
            "answer": "A fictional web interview answer."
        }) as response:
            result = json.loads(response.read())
        assert result["candidate"]["status"] == "pending_review"
        assert result["candidate"]["memory_id"] is None
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_web_cognitive_report_and_social_import_preview(tmp_path: Path):
    server, thread = start_server(tmp_path)
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        with urlopen(base + "/api/cognitive-report") as response:
            report = json.loads(response.read())
        assert "life_experience" in report["models"]

        with post_json(base, "/api/ingest-preview", {
            "source_type": "weibo", "filename": "synthetic.json",
            "content": json.dumps({"posts": [{"id": "SYN-WEB-WB-001", "text": "Synthetic post"}]}),
            "authorization_confirmed": True
        }) as response:
            preview = json.loads(response.read())
        assert preview["candidate_count"] == 1
        assert preview["review_status"] == "pending_review"
        assert preview["records"][0]["source_post_id"] == "SYN-WEB-WB-001"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_web_import_preview_requires_authorization(tmp_path: Path):
    server, thread = start_server(tmp_path)
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        request = Request(base + "/api/ingest-preview", data=json.dumps({
            "source_type": "weibo", "filename": "synthetic.json",
            "content": '{"posts":[{"id":"SYN-1","text":"Synthetic"}]}',
            "authorization_confirmed": False
        }).encode(), headers={"Content-Type": "application/json"}, method="POST")
        try:
            urlopen(request)
        except HTTPError as exc:
            assert exc.code == 403
        else:
            raise AssertionError("Expected explicit import authorization")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_web_import_commit_requires_second_explicit_confirmation_and_is_idempotent(tmp_path: Path):
    server, thread = start_server(tmp_path)
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        payload = {
            "source_type": "weibo",
            "filename": "synthetic.json",
            "content": json.dumps({"posts": [{
                "id": "SYN-WEB-COMMIT-001",
                "text": "Synthetic post approved for pending-review import",
                "created_at": "2024-01-01"
            }]}),
            "authorization_confirmed": True,
            "confirm_import_commit": True,
        }
        with post_json(base, "/api/ingest-commit", payload) as response:
            first = json.loads(response.read())
        assert first["imported_count"] == 1
        assert first["review_status"] == "pending_review"

        with post_json(base, "/api/ingest-commit", payload) as response:
            second = json.loads(response.read())
        assert second["imported_count"] == 0
        assert second["duplicate_count"] == 1

        from opdm.archive.database import connect_readonly
        with connect_readonly(tmp_path / "features.sqlite") as con:
            row = con.execute(
                "SELECT memory_type,status,source_context FROM memory_records WHERE content='Synthetic post approved for pending-review import'"
            ).fetchone()
        assert row["memory_type"] == "needs_confirmation"\n        assert row["status"] == "pending_review"\n        assert "SYN-WEB-COMMIT-001" in row["source_context"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_web_import_commit_requires_explicit_commit_flag(tmp_path: Path):
    server, thread = start_server(tmp_path)
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        payload = {
            "source_type": "weibo",
            "filename": "synthetic.json",
            "content": json.dumps({"posts": [{"id": "SYN-WEB-COMMIT-002", "text": "Synthetic"}]}),
            "authorization_confirmed": True,
            "confirm_import_commit": False,
        }
        try:
            post_json(base, "/api/ingest-commit", payload)
        except HTTPError as exc:
            assert exc.code == 403
        else:
            raise AssertionError("Expected explicit commit confirmation")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
