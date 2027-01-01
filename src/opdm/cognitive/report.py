"""Evidence-linked cognitive report assembly. No personality inference is generated here."""
from datetime import datetime, timezone
from uuid import uuid4

MODEL_DEFINITIONS = {
    "life_experience": {
        "title": "人生经历模型",
        "categories": {"basic_profile", "career", "relationships", "life_events"},
    },
    "personality_behavior": {
        "title": "性格与行为模型",
        "categories": {"personality", "lifestyle"},
    },
    "thinking_decisions": {
        "title": "思维与决策模型",
        "categories": {"thinking_patterns", "decision", "career"},
    },
    "values_motivation": {
        "title": "价值观与动机模型",
        "categories": {"values", "motivation"},
    },
    "goals_development": {
        "title": "目标与发展模型",
        "categories": {"future_plans", "goals"},
    },
}

APPROVED_TYPES = {"confirmed_fact", "personal_opinion"}


def _evidence_item(record: dict) -> dict:
    return {
        "memory_id": record["memory_id"],
        "category": record.get("category"),
        "title": record.get("title"),
        "content": record.get("content"),
        "memory_type": record.get("memory_type"),
        "source_type": record.get("source_type"),
        "source_ref": record.get("source_ref"),
        "source_context": record.get("source_context"),
        "event_date_start": record.get("event_date_start"),
        "event_date_end": record.get("event_date_end"),
        "recorded_at": record.get("recorded_at"),
    }


def build_cognitive_report(
    records: list[dict],
    *,
    report_id: str | None = None,
    generated_at: str | None = None,
    min_evidence: int = 2,
) -> dict:
    """Assemble evidence and uncertainty flags; do not infer traits or motives."""
    if min_evidence < 1:
        raise ValueError("min_evidence must be at least 1")

    models = {}
    used_ids = set()
    pending_observations = []
    unmapped = []

    for record in records:
        if not isinstance(record, dict) or not record.get("memory_id"):
            raise ValueError("Every report input record must have a memory_id")
        memory_type = record.get("memory_type")
        status = record.get("status")
        is_current = record.get("is_current", 1) not in (0, False)
        if memory_type == "ai_observation":
            pending_observations.append({
                "memory_id": record["memory_id"],
                "title": record.get("title"),
                "content": record.get("content"),
                "status": status or "unknown",
                "source_ref": record.get("source_ref"),
                "review_required": True,
            })
            continue
        if memory_type not in APPROVED_TYPES or status != "confirmed" or not is_current:
            continue
        used_ids.add(record["memory_id"])

    for model_id, definition in MODEL_DEFINITIONS.items():
        evidence = []
        for record in records:
            if record.get("memory_id") not in used_ids:
                continue
            if record.get("category") in definition["categories"]:
                evidence.append(_evidence_item(record))
        evidence.sort(key=lambda item: (item.get("event_date_start") or "", item["memory_id"]))
        enough = len(evidence) >= min_evidence
        models[model_id] = {
            "title": definition["title"],
            "assessment_status": "evidence_available" if enough else "insufficient_evidence",
            "evidence_count": len(evidence),
            "evidence": evidence,
            "summary": None,
            "limitations": [] if enough else [
                f"Fewer than {min_evidence} approved records are available for this model.",
                "No personality, motive, or behavioral conclusion has been generated.",
            ],
        }

    mapped_categories = set().union(*(definition["categories"] for definition in MODEL_DEFINITIONS.values()))
    for record in records:
        if record.get("memory_type") in APPROVED_TYPES and record.get("status") == "confirmed":
            if record.get("category") not in mapped_categories:
                unmapped.append(_evidence_item(record))

    report = {
        "report_schema_version": "1.0",
        "report_id": report_id or "COG-" + uuid4().hex,
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "method": "evidence_assembly_only",
        "models": models,
        "ai_observations_pending_review": pending_observations,
        "unmapped_records": unmapped,
        "governance": {
            "approved_memory_types": sorted(APPROVED_TYPES),
            "ai_observations_are_not_facts": True,
            "thin_evidence_generates_no_conclusion": True,
            "source_traceability_required": True,
        },
    }
    validate_report(report)
    return report


def validate_report(report: dict) -> None:
    if report.get("report_schema_version") != "1.0":
        raise ValueError("Unsupported cognitive report schema version")
    if set(report.get("models", {})) != set(MODEL_DEFINITIONS):
        raise ValueError("Cognitive report must contain exactly five models")
    for model_id, model in report["models"].items():
        if model["evidence_count"] != len(model["evidence"]):
            raise ValueError(f"{model_id}: evidence_count does not match evidence")
        seen = set()
        for item in model["evidence"]:
            if not item.get("memory_id"):
                raise ValueError(f"{model_id}: evidence item missing memory_id")
            if item["memory_id"] in seen:
                raise ValueError(f"{model_id}: duplicate evidence memory_id")
            seen.add(item["memory_id"])
            if item.get("memory_type") not in APPROVED_TYPES:
                raise ValueError(f"{model_id}: unapproved memory type in evidence")
    for item in report.get("ai_observations_pending_review", []):
        if not item.get("memory_id") or item.get("review_required") is not True:
            raise ValueError("AI observations must remain explicitly marked for review")


def build_report_from_database(db_path, *, report_id=None, generated_at=None, min_evidence=2):
    """Read the archive without write access and assemble an evidence-linked report."""
    from opdm.archive.database import connect_readonly

    with connect_readonly(db_path) as con:
        rows = con.execute(
            """SELECT memory_id,category,title,content,memory_type,status,source_type,
                      source_ref,source_context,event_date_start,event_date_end,recorded_at,is_current
               FROM memory_records ORDER BY memory_id"""
        ).fetchall()
        records = [dict(row) for row in rows]
    return build_cognitive_report(
        records, report_id=report_id, generated_at=generated_at, min_evidence=min_evidence
    )
