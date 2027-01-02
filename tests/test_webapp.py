import json
from pathlib import Path
from threading import Thread
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from opdm.archive.database import initialize_database
from opdm.archive.importer import import_records
from opdm.webapp import create_server


class FakeProvider:
    def __init__(self, **kwargs):
        pass

    def complete(self, messages):
        return "Synthetic response [SYN-WEB-001]."


def start_server(tmp_path: Path, provider_factory=None):
    db = tmp_path / "web.sqlite"
    session = tmp_path / "web.chat.json"
    initialize_database(db)
    import_records(db, [{
        "memory_id": "SYN-WEB-001", "category": "career", "title": "Synthetic career",
        "content": "Synthetic career record", "memory_type": "confirmed_fact",
        "source_type": "interview", "recorded_at": "2027-01-01", "status": "confirmed"
    }], commit=True)
    server = create_server(str(db), str(session), provider_factory=provider_factory or FakeProvider)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def test_local_web_ui_status_and_search(tmp_path: Path):
    server, thread = start_server(tmp_path)
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        with urlopen(base + "/api/status") as response:
            status = json.loads(response.read())
        assert status["total_memories"] == 1
        with urlopen(base + "/api/search?q=career") as response:
            results = json.loads(response.read())
        assert results[0]["memory_id"] == "SYN-WEB-001"
        with urlopen(base + "/") as response:
            assert b"ATHENA" in response.read()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_local_web_chat_requires_explicit_consent(tmp_path: Path):
    server, thread = start_server(tmp_path)
    try:
        request = Request(
            f"http://127.0.0.1:{server.server_port}/api/chat",
            data=json.dumps({"question": "career", "allow_model_processing": False}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urlopen(request)
        except HTTPError as exc:
            assert exc.code == 403
        else:
            raise AssertionError("Expected explicit model-processing consent to be required")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_local_web_chat_with_consent_persists_session(tmp_path: Path):
    server, thread = start_server(tmp_path)
    try:
        request = Request(
            f"http://127.0.0.1:{server.server_port}/api/chat",
            data=json.dumps({"question": "career", "allow_model_processing": True}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            result = json.loads(response.read())
        assert result["answer"].startswith("Synthetic response")
        assert result["citation_validation_passed"] is True
        session = json.loads((tmp_path / "web.chat.json").read_text(encoding="utf-8"))
        assert len(session["turns"]) == 1
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_web_server_rejects_non_loopback_bind_host(tmp_path: Path):
    import pytest
    with pytest.raises(ValueError, match="loopback"):
        create_server(str(tmp_path / "db.sqlite"), str(tmp_path / "chat.json"), host="0.0.0.0")


def test_web_ui_rejects_host_header_not_matching_loopback_origin(tmp_path: Path):
    server, thread = start_server(tmp_path)
    try:
        import socket
        connection = socket.create_connection(("127.0.0.1", server.server_port))
        connection.sendall(
            f"GET /api/status HTTP/1.1\\r\\nHost: attacker.example:{server.server_port}\\r\\nConnection: close\\r\\n\\r\\n".encode()
        )
        response = connection.recv(1024)
        assert b"403" in response.split(b"\\r\\n", 1)[0]
        connection.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_web_ui_rejects_cross_origin_post(tmp_path: Path):
    server, thread = start_server(tmp_path)
    try:
        request = Request(
            f"http://127.0.0.1:{server.server_port}/api/chat",
            data=json.dumps({"question": "career", "allow_model_processing": False}).encode(),
            headers={
                "Content-Type": "application/json",
                "Origin": f"http://attacker.example:{server.server_port}",
            },
            method="POST",
        )
        try:
            urlopen(request)
        except HTTPError as exc:
            assert exc.code == 403
        else:
            raise AssertionError("Expected cross-origin request to be rejected")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
