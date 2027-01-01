import json
from pathlib import Path

import pytest

from opdm.ingestion.common import ingest_file, export_candidates


def test_weibo_json_export_normalizes_posts_and_preserves_provenance(tmp_path: Path) -> None:
    source = tmp_path / "weibo.json"
    source.write_text(json.dumps({
        "posts": [{
            "id": "SYN-WB-001",
            "text": "Synthetic public test post",
            "created_at": "2024-01-02T10:30:00+08:00",
            "visibility": "public",
            "is_repost": True,
            "original_author": "Synthetic author",
            "media": [{"type": "image", "url": "https://example.invalid/synthetic.jpg"}]
        }]
    }), encoding="utf-8")
    batch = ingest_file(source, source_type="weibo", authorization_confirmed=True)
    assert len(batch.records) == 1
    row = batch.records[0]
    assert row["source_post_id"] == "SYN-WB-001"
    assert row["content"] == "Synthetic public test post"
    assert row["created_at"] == "2024-01-02T10:30:00+08:00"
    assert row["is_repost"] is True
    assert row["original_author"] == "Synthetic author"
    assert row["review_status"] == "pending_review"
    assert row["media"][0]["url"].endswith("synthetic.jpg")


def test_wechat_moments_json_export_normalizes_visibility(tmp_path: Path) -> None:
    source = tmp_path / "moments.json"
    source.write_text(json.dumps({"moments": [{
        "id": "SYN-WX-001",
        "content": "Fictional moments entry",
        "create_time": "2023-05-06 09:00:00",
        "visibility": "friends_only",
        "media": []
    }]}), encoding="utf-8")
    batch = ingest_file(source, source_type="wechat_moments", authorization_confirmed=True)
    assert batch.records[0]["source_type"] == "wechat_moments"
    assert batch.records[0]["visibility"] == "friends_only"
    assert batch.records[0]["review_status"] == "pending_review"


def test_import_requires_explicit_authorization_confirmation(tmp_path: Path) -> None:
    source = tmp_path / "weibo.json"
    source.write_text(json.dumps({"posts": [{"id": "SYN-1", "text": "Synthetic"}]}), encoding="utf-8")
    with pytest.raises(PermissionError, match="authorization"):
        ingest_file(source, source_type="weibo", authorization_confirmed=False)


def test_import_rejects_duplicate_post_ids(tmp_path: Path) -> None:
    source = tmp_path / "weibo.json"
    source.write_text(json.dumps({"posts": [
        {"id": "SYN-DUP", "text": "One"},
        {"id": "SYN-DUP", "text": "Two"}
    ]}), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        ingest_file(source, source_type="weibo", authorization_confirmed=True)


def test_unknown_timestamps_are_not_invented(tmp_path: Path) -> None:
    source = tmp_path / "weibo.json"
    source.write_text(json.dumps({"posts": [{"id": "SYN-NODATE", "text": "No date"}]}), encoding="utf-8")
    batch = ingest_file(source, source_type="weibo", authorization_confirmed=True)
    assert batch.records[0]["created_at"] is None


def test_jsonl_export_contains_only_normalized_candidate_records(tmp_path: Path) -> None:
    source = tmp_path / "weibo.json"
    source.write_text(json.dumps({"posts": [{"id": "SYN-EXP-001", "text": "Synthetic export"}]}), encoding="utf-8")
    batch = ingest_file(source, source_type="weibo", authorization_confirmed=True)
    output = tmp_path / "candidates.jsonl"
    export_candidates(batch, output)
    exported = json.loads(output.read_text(encoding="utf-8").strip())
    assert exported["source_type"] == "weibo"
    assert exported["review_status"] == "pending_review"
    assert "raw_payload" not in exported


def test_unsupported_source_is_rejected(tmp_path: Path) -> None:
    source = tmp_path / "input.json"
    source.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported source_type"):
        ingest_file(source, source_type="unknown", authorization_confirmed=True)
