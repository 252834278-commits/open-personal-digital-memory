from pathlib import Path
import json

import pytest

from opdm.cli import main


def test_ingest_cli_requires_explicit_authorization(tmp_path: Path) -> None:
    source = tmp_path / "weibo.json"
    source.write_text(json.dumps({"posts": [{"id": "SYN-CLI-1", "text": "Synthetic"}]}), encoding="utf-8")
    output = tmp_path / "candidate.jsonl"
    result = main(["ingest", "--source", "weibo", "--input", str(source), "--output", str(output)])
    assert result == 2
    assert not output.exists()


def test_ingest_cli_exports_pending_review_candidates(tmp_path: Path, capsys) -> None:
    source = tmp_path / "moments.json"
    source.write_text(json.dumps({"moments": [{
        "id": "SYN-CLI-WX-1", "content": "Synthetic moments", "visibility": "friends_only"
    }]}), encoding="utf-8")
    output = tmp_path / "candidates.jsonl"
    result = main([
        "ingest", "--source", "wechat_moments", "--input", str(source),
        "--output", str(output), "--confirm-authorized-source"
    ])
    assert result == 0
    row = json.loads(output.read_text(encoding="utf-8").strip())
    assert row["review_status"] == "pending_review"
    assert row["visibility"] == "friends_only"
    assert "1" in capsys.readouterr().out


def test_ingest_cli_refuses_to_overwrite_candidate_file(tmp_path: Path) -> None:
    source = tmp_path / "weibo.json"
    source.write_text(json.dumps({"posts": [{"id": "SYN-CLI-2", "text": "Synthetic"}]}), encoding="utf-8")
    output = tmp_path / "existing.jsonl"
    output.write_text("preserve", encoding="utf-8")
    result = main([
        "ingest", "--source", "weibo", "--input", str(source),
        "--output", str(output), "--confirm-authorized-source"
    ])
    assert result == 2
    assert output.read_text(encoding="utf-8") == "preserve"
