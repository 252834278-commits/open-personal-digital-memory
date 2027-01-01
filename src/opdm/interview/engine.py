"""Transparent nine-dimension life interview state engine."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
from uuid import uuid4

DIMENSIONS = {
    "basic_profile": {
        "title": "个人基本信息",
        "completion_criteria": "当前人生阶段、主要社会角色和现实约束已有足够信息。",
        "question_id": "basic_profile.core",
        "question": "你目前处于怎样的人生阶段？有哪些主要角色和现实约束影响着你的日常选择？",
        "purpose": "了解当前生活背景，避免脱离现实条件提供建议。",
    },
    "career": {
        "title": "工作与事业",
        "completion_criteria": "主要职业经历、关键转折、重要选择、取舍和结果可以形成连贯时间线。",
        "question_id": "career.core",
        "question": "回顾你的职业经历，哪一次转折最明显地改变了后续方向？当时你依据什么作出选择，实际结果是什么？",
        "purpose": "还原职业选择的背景、判断依据和结果。",
    },
    "relationships": {
        "title": "家庭与关系",
        "completion_criteria": "重要关系的演变、相处方式、责任和个人边界已有具体情境支持。",
        "question_id": "relationships.core",
        "question": "有哪些重要关系在不同人生阶段发生过明显变化？这些变化怎样影响了你？",
        "purpose": "理解关系变化、责任和边界。",
    },
    "personality": {
        "title": "性格特点",
        "completion_criteria": "主要行为和情绪模式有多个情境支持，并记录至少一个例外或反例。",
        "question_id": "personality.core",
        "question": "在压力、冲突或不确定的情境下，你通常会怎样反应？有没有一次经历与你平时的反应不同？",
        "purpose": "从具体情境理解行为模式，并主动寻找反例。",
    },
    "thinking_patterns": {
        "title": "思维方式",
        "completion_criteria": "至少还原一个真实决策过程，包括信息来源、判断依据、风险评估和事后修正。",
        "question_id": "thinking_patterns.core",
        "question": "讲一件你曾经认真权衡、后来作出决定的事情：你当时掌握了哪些信息，如何判断风险，后来有没有改变看法？",
        "purpose": "还原真实决策过程和纠错方式。",
    },
    "lifestyle": {
        "title": "生活方式",
        "completion_criteria": "日常时间、长期习惯、兴趣和精力恢复方式已有实际行为信息。",
        "question_id": "lifestyle.core",
        "question": "如果观察你最近一个普通星期，时间和精力通常实际花在哪里？哪些活动会让你恢复精力？",
        "purpose": "区分理想生活与真实时间分配。",
    },
    "values": {
        "title": "价值观",
        "completion_criteria": "价值排序有真实利益冲突和实际代价作为依据，而非只有抽象表态。",
        "question_id": "values.core",
        "question": "回想一次你必须在两件重要事情之间取舍的经历：最后选择了什么，又为此放弃或承担了什么？",
        "purpose": "从真实取舍理解价值排序。",
    },
    "life_events": {
        "title": "人生经历",
        "completion_criteria": "重要人生节点具备背景、时间精度、前后变化及本人解释。",
        "question_id": "life_events.core",
        "question": "有哪些人生经历让你对自己、他人或世界的看法发生了明显变化？其中最重要的一次是什么？",
        "purpose": "建立关键事件及其前后变化。",
    },
    "future_plans": {
        "title": "未来规划",
        "completion_criteria": "愿景、阶段目标、当前行动、现实限制和可能改变方向的条件已区分。",
        "question_id": "future_plans.core",
        "question": "未来三到五年，你最希望生活发生哪些具体变化？目前正在做什么，最大的现实限制是什么？",
        "purpose": "区分愿景、目标、行动和限制。",
    },
}

STATUSES = {
    "not_covered",
    "has_clues",
    "needs_detail",
    "stage_sufficient",
    "deferred",
    "material_unavailable",
}
COMPLETED_STATUSES = {"stage_sufficient"}


def new_session(*, session_id: str | None = None, max_questions: int = 10) -> dict:
    if max_questions < 1:
        raise ValueError("max_questions must be at least 1")
    return {
        "schema_version": "1.0",
        "session_id": session_id or "INT-" + uuid4().hex,
        "max_questions": max_questions,
        "questions_asked": 0,
        "dimensions": {
            key: {"status": "not_covered", "evidence": [], "gaps": [], "notes": ""}
            for key in DIMENSIONS
        },
        "asked_question_ids": [],
        "answer_history": [],
        "candidates": [],
    }


def _validate_state(state: dict) -> None:
    if not isinstance(state, dict) or state.get("schema_version") != "1.0":
        raise ValueError("Unsupported interview state")
    if not isinstance(state.get("dimensions"), dict):
        raise ValueError("Interview state has no dimensions map")
    missing = set(DIMENSIONS) - set(state["dimensions"])
    if missing:
        raise ValueError("Interview state missing dimensions: " + ", ".join(sorted(missing)))


def get_progress(state: dict) -> dict:
    _validate_state(state)
    counts = {status: 0 for status in STATUSES}
    for value in state["dimensions"].values():
        status = value.get("status")
        if status not in STATUSES:
            raise ValueError("Unknown status in interview state: " + str(status))
        counts[status] += 1
    completed = sum(counts[s] for s in COMPLETED_STATUSES)
    return {
        "total_dimensions": len(DIMENSIONS),
        "counts": counts,
        "completed": completed,
        "remaining": len(DIMENSIONS) - completed - counts["deferred"] - counts["material_unavailable"],
        "deferred": counts["deferred"],
        "material_unavailable": counts["material_unavailable"],
        "questions_asked": int(state.get("questions_asked", 0)),
        "max_questions": int(state.get("max_questions", 10)),
    }


def update_dimension(
    state: dict,
    dimension_id: str,
    status: str,
    *,
    evidence: list[str] | None = None,
    gaps: list[str] | None = None,
    notes: str | None = None,
    reason: str | None = None,
) -> dict:
    _validate_state(state)
    if dimension_id not in DIMENSIONS:
        raise ValueError("Unknown dimension: " + dimension_id)
    if status not in STATUSES:
        raise ValueError("Unknown status: " + status)
    updated = deepcopy(state)
    current = updated["dimensions"][dimension_id]
    current["status"] = status
    if evidence is not None:
        current["evidence"] = list(evidence)
    if gaps is not None:
        current["gaps"] = list(gaps)
    if notes is not None:
        current["notes"] = notes
    current["status_reason"] = reason
    return updated


def select_next_question(
    state: dict,
    *,
    priority_order: list[str] | None = None,
) -> dict | None:
    _validate_state(state)
    if state.get("questions_asked", 0) >= state.get("max_questions", 10):
        return None
    order = priority_order or list(DIMENSIONS)
    unknown = set(order) - set(DIMENSIONS)
    if unknown:
        raise ValueError("Unknown dimensions in priority_order: " + ", ".join(sorted(unknown)))
    for dimension_id in order:
        dimension_state = state["dimensions"][dimension_id]
        question_id = DIMENSIONS[dimension_id]["question_id"]
        if dimension_state["status"] in {"stage_sufficient", "deferred", "material_unavailable"}:
            continue
        if question_id in state.get("asked_question_ids", []):
            continue
        definition = DIMENSIONS[dimension_id]
        return {
            "dimension_id": dimension_id,
            "dimension_title": definition["title"],
            "question_id": question_id,
            "question": definition["question"],
            "purpose": definition["purpose"],
            "completion_criteria": definition["completion_criteria"],
        }
    return None


def record_answer(
    state: dict,
    *,
    dimension_id: str,
    question_id: str,
    answer: str,
    prompted: bool = False,
    recorded_at: str | None = None,
    event_date_start: str | None = None,
    event_date_end: str | None = None,
) -> tuple[dict, dict]:
    _validate_state(state)
    if dimension_id not in DIMENSIONS:
        raise ValueError("Unknown dimension: " + dimension_id)
    expected_question = DIMENSIONS[dimension_id]["question_id"]
    if question_id != expected_question:
        raise ValueError("Question does not belong to the selected dimension")
    if question_id in state.get("asked_question_ids", []):
        raise ValueError("Question has already been answered")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("answer cannot be empty")
    if state.get("questions_asked", 0) >= state.get("max_questions", 10):
        raise ValueError("Interview question limit reached")
    timestamp = recorded_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    question = DIMENSIONS[dimension_id]["question"]
    candidate = {
        "candidate_id": "cand_" + uuid4().hex,
        "memory_id": None,
        "category": dimension_id,
        "title": DIMENSIONS[dimension_id]["title"] + "访谈回答候选",
        "content": answer.strip(),
        "original_expression": answer,
        "memory_type": "needs_confirmation",
        "source_type": "interview",
        "source_context": question,
        "question_id": question_id,
        "prompted": bool(prompted),
        "event_date_start": event_date_start,
        "event_date_end": event_date_end,
        "recorded_at": timestamp,
        "status": "pending_review",
    }
    updated = deepcopy(state)
    updated["asked_question_ids"].append(question_id)
    updated["questions_asked"] += 1
    updated["answer_history"].append({
        "dimension_id": dimension_id,
        "question_id": question_id,
        "recorded_at": timestamp,
        "prompted": bool(prompted),
    })
    updated["candidates"].append(candidate)
    if updated["dimensions"][dimension_id]["status"] == "not_covered":
        updated["dimensions"][dimension_id]["status"] = "has_clues"
    return updated, candidate



def save_session(state: dict, path: str | Path, *, overwrite: bool = True) -> Path:
    """Persist interview state atomically; initialization can refuse overwrites."""
    _validate_state(state)
    destination = Path(path).expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(state, ensure_ascii=False, indent=2) + "\\n"
    if not overwrite:
        try:
            with destination.open("x", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
        except FileExistsError:
            raise FileExistsError(f"Interview state already exists: {destination}")
        return destination

    fd, temporary_name = tempfile.mkstemp(prefix=".athena-interview-", dir=destination.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


def load_session(path: str | Path) -> dict:
    """Load and validate a local interview state file."""
    source = Path(path).expanduser()
    if not source.is_file():
        raise FileNotFoundError(f"Interview state not found: {source}")
    try:
        state = json.loads(source.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid interview state JSON: {exc}") from exc
    _validate_state(state)
    return state
