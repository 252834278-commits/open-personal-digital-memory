"""Validate interview batches and export candidate records to JSONL."""
from pathlib import Path
import json

MEMORY_TYPES = {"confirmed_fact", "personal_opinion", "ai_observation", "needs_confirmation"}
SOURCE_TYPES = {"interview", "weibo", "wechat_moments", "document", "user_correction", "other"}
STATUSES = {"pending_review", "confirmed", "superseded", "rejected", "needs_clarification"}
PRIVACY = {"normal", "private", "sensitive"}
REQUIRED = {"memory_id", "category", "title", "content", "memory_type", "source_type", "recorded_at"}


def validate_batch(batch: dict) -> list[dict]:
    if not isinstance(batch, dict) or not isinstance(batch.get("records"), list) or not batch["records"]:
        raise ValueError("Batch must be an object with a non-empty records array.")
    ids = []
    for index, row in enumerate(batch["records"], 1):
        if not isinstance(row, dict):
            raise ValueError(f"record {index}: must be an object")
        missing = REQUIRED - {key for key, value in row.items() if value not in (None, "")}
        if missing:
            raise ValueError(f"record {index}: missing fields: {', '.join(sorted(missing))}")
        if row["memory_type"] not in MEMORY_TYPES:
            raise ValueError(f"record {index}: invalid memory_type")
        if row["source_type"] not in SOURCE_TYPES:
            raise ValueError(f"record {index}: invalid source_type")
        if row.get("status", "pending_review") not in STATUSES:
            raise ValueError(f"record {index}: invalid status")
        if row.get("privacy_level", "private") not in PRIVACY:
            raise ValueError(f"record {index}: invalid privacy_level")
        if row["memory_type"] == "ai_observation" and row.get("status", "pending_review") == "confirmed":
            raise ValueError(f"record {index}: AI observation cannot be confirmed")
        ids.append(row["memory_id"])
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate memory_id inside batch.")
    return list(batch["records"])


def export_jsonl(records: list[dict], output_path: str | Path) -> Path:
    output = Path(output_path).expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records), encoding="utf-8")
    return output
