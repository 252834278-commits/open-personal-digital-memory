"""Weibo user-export adapter. No login, crawling, or network access."""
from typing import Any


def normalize_weibo_record(row: dict[str, Any], line_number: int) -> dict[str, Any]:
    if not isinstance(row, dict):
        raise ValueError(f"record {line_number}: expected an object")
    post_id = row.get("id") or row.get("mid") or row.get("idstr")
    content = row.get("text") or row.get("full_text") or row.get("content")
    if post_id in (None, ""):
        raise ValueError(f"record {line_number}: missing Weibo post ID")
    if content in (None, ""):
        raise ValueError(f"record {line_number}: missing Weibo text")
    media = row.get("media") or row.get("pics") or []
    if not isinstance(media, list):
        raise ValueError(f"record {line_number}: media must be an array")
    normalized_media = []
    for item in media:
        if isinstance(item, str):
            normalized_media.append({"url": item, "media_type": "unknown"})
        elif isinstance(item, dict):
            url = item.get("url") or item.get("original_url") or item.get("large")
            if url:
                normalized_media.append({"url": str(url), "media_type": str(item.get("type", "unknown"))})
    repost = row.get("reposted_status") or {}
    original_author = row.get("original_author")
    if not original_author and isinstance(repost, dict):
        user = repost.get("user") or {}
        if isinstance(user, dict):
            original_author = user.get("screen_name")
    return {
        "source_type": "weibo",
        "source_post_id": str(post_id),
        "content": str(content),
        "created_at": row.get("created_at") or row.get("publish_time"),
        "visibility": row.get("visibility") or row.get("visible") or "unknown",
        "is_repost": bool(row.get("is_repost") or row.get("retweeted_status") or repost),
        "original_author": str(original_author) if original_author else None,
        "media": normalized_media,
        "review_status": "pending_review",
        "provenance": {"adapter": "weibo-json-v1", "record_number": line_number}
    }
