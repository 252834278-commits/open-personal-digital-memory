"""Common, local-only ingestion pipeline for authorized social exports."""
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from .weibo.adapter import normalize_weibo_record
from .wechat_moments.adapter import normalize_wechat_record

SUPPORTED_SOURCES = {"weibo", "wechat_moments"}


@dataclass(frozen=True)
class IngestionBatch:
    source_type: str
    records: list[dict[str, Any]]
    source_file: str


def _load_records(path: Path) -> list[dict]:
    if path.suffix.lower() in {".jsonl", ".ndjson"}:
        records = []
        with path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    raise ValueError(f"line {line_number}: invalid JSON: {exc}") from exc
        return records
    if path.suffix.lower() != ".json":
        raise ValueError("Supported input formats are .json, .jsonl and .ndjson")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        raise ValueError("JSON export must be an object or an array")
    for key in ("posts", "moments", "records", "items"):
        if isinstance(payload.get(key), list):
            return payload[key]
    raise ValueError("JSON export must contain a posts, moments, records, or items array")


def ingest_file(path: str | Path, *, source_type: str, authorization_confirmed: bool = False) -> IngestionBatch:
    """Normalize a user-provided authorized export; never accesses a platform."""
    if source_type not in SUPPORTED_SOURCES:
        raise ValueError(f"Unsupported source_type: {source_type}")
    if authorization_confirmed is not True:
        raise PermissionError("Explicit confirmation of authorization is required before importing this source")
    source_path = Path(path).expanduser()
    if not source_path.is_file():
        raise FileNotFoundError(f"Source export not found: {source_path}")
    raw_records = _load_records(source_path)
    normalizer = normalize_weibo_record if source_type == "weibo" else normalize_wechat_record
    normalized = [normalizer(row, index) for index, row in enumerate(raw_records, 1)]
    ids = [row["source_post_id"] for row in normalized]
    if len(ids) != len(set(ids)):
        raise ValueError("Input contains duplicate source post IDs")
    return IngestionBatch(source_type=source_type, records=normalized, source_file=source_path.name)


def export_candidates(batch: IngestionBatch, output_path: str | Path) -> Path:
    """Export normalized candidates as JSONL; review_status remains pending_review."""
    output = Path(output_path).expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        for record in batch.records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return output


def commit_candidates_to_archive(db_path: str | Path, batch: IngestionBatch) -> dict:
    """Append imported social items as pending-review memories; never auto-confirm."""
    from datetime import datetime, timezone
    import hashlib
    import sqlite3
    from opdm.archive.database import connect_readonly
    from opdm.archive.importer import import_records

    source_name = "Weibo" if batch.source_type == "weibo" else "WeChat Moments"
    candidates = []
    duplicate_count = 0
    for item in batch.records:
        source_identity = f"{batch.source_type}:{item['source_post_id']}"
        digest = hashlib.sha256(source_identity.encode("utf-8")).hexdigest()[:20]
        source_id = f"SRC-SOCIAL-{digest}"
        with connect_readonly(db_path) as con:
            exists = con.execute(
                "SELECT 1 FROM memory_records WHERE source_ref=? LIMIT 1", (source_id,)
            ).fetchone()
        if exists:
            duplicate_count += 1
            continue
        provenance = {
            "source_post_id": item["source_post_id"],
            "created_at": item.get("created_at"),
            "visibility": item.get("visibility"),
            "is_repost": item.get("is_repost"),
            "original_author": item.get("original_author"),
            "media": item.get("media", []),
            "adapter_provenance": item.get("provenance"),
        }
        candidates.append({
            "memory_id": f"SOC-{batch.source_type.upper()}-{digest}",
            "source_id": source_id,
            "source_name": source_name,
            "source_notes": "Imported from a user-authorized local export; original platform item ID is preserved in source_context.",
            "collection_method": "user_authorized_file_import",
            "processing_location": "local",
            "category": "digital_trace",
            "title": f"{source_name} item {item['source_post_id']}",
            "content": item["content"],
            "memory_type": "needs_confirmation",
            "source_type": batch.source_type,
            "source_context": json.dumps(provenance, ensure_ascii=False),
            "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "status": "pending_review",
            "privacy_level": "private",
        })
    if candidates:
        result = import_records(db_path, candidates, commit=True)
        imported_count = result.imported_records
    else:
        imported_count = 0
    return {
        "imported_count": imported_count,
        "duplicate_count": duplicate_count,
        "review_status": "pending_review",
        "auto_confirmed": 0,
    }
