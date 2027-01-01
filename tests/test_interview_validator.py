import json
from pathlib import Path

import pytest

from opdm.interview.validator import validate_batch, export_jsonl


def test_valid_batch_exports_jsonl(tmp_path: Path) -> None:
    batch = {"batch_id": "SYN-BATCH-001", "records": [{
        "memory_id": "SYN-MEM-004", "category": "career", "title": "Synthetic title",
        "content": "Fictional content.", "memory_type": "confirmed_fact",
        "source_type": "interview", "recorded_at": "2027-01-01"
    }]}
    parsed = validate_batch(batch)
    output = tmp_path / "out.jsonl"
    export_jsonl(parsed, output)
    assert json.loads(output.read_text(encoding="utf-8"))["memory_id"] == "SYN-MEM-004"


def test_batch_rejects_duplicate_memory_ids() -> None:
    row = {
        "memory_id": "SYN-MEM-005", "category": "career", "title": "Synthetic",
        "content": "Fictional.", "memory_type": "confirmed_fact",
        "source_type": "interview", "recorded_at": "2027-01-01"
    }
    with pytest.raises(ValueError, match="Duplicate"):
        validate_batch({"records": [row, row]})
