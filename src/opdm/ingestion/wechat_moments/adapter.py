"""WeChat Moments user-assisted export adapter. No device or account access."""
from typing import Any


def normalize_wechat_record(row: dict[str, Any], line_number: int) -> dict[str, Any]:
    if not isinstance(row, dict):
        raise ValueError(f"record {line_number}: expected an object")
    post_id = row.get("id") or row.get("moment_id") or row.get("sns_id")
    content = row.get("content") or row.get("text")
    if post_id in (None, ""):
        raise ValueError(f"record {line_number}: missing Moments record ID")
    if content in (None, ""):
        raise ValueError(f"record {line_number}: missing Moments content")
    media = row.get("media") or row.get("attachments") or []
    if not isinstance(media, list):
        raise ValueError(f"record {line_number}: media must be an array")
    normalized_media = []
    for item in media:
        if isinstance(item, str):
            normalized_media.append({"url": item, "media_type": "unknown"})
        elif isinstance(item, dict):
            url = item.get("url") or item.get("local_path")
            if url:
                normalized_media.append({"url": str(url), "media_type": str(item.get("type", "unknown"))})
    return {
        "source_type": "wechat_moments",
        "source_post_id": str(post_id),
        "content": str(content),
        "created_at": row.get("create_time") or row.get("created_at") or row.get("timestamp"),
        "visibility": row.get("visibility") or row.get("scope") or "unknown",
        "is_repost": False,
        "original_author": None,
        "media": normalized_media,
        "review_status": "pending_review",
        "provenance": {"adapter": "wechat-moments-json-v1", "record_number": line_number}
    }
