from pathlib import Path

import pytest

from opdm.archive.database import initialize_database, connect_readonly
from opdm.archive.importer import import_records
from opdm.archive.revisions import revise_memory, list_potential_conflicts


def seed(db):
    initialize_database(db)
    import_records(db, [
        {
            "memory_id": "SYN-REV-001", "category": "career", "title": "Career decision",
            "content": "Synthetic user chose a product role in 2021.",
            "memory_type": "confirmed_fact", "source_type": "interview",
            "source_ref": "SYN-SOURCE-001", "source_context": "Synthetic interview",
            "event_date_start": "2021", "recorded_at": "2027-01-01",
            "status": "confirmed"
        },
        {
            "memory_id": "SYN-REV-002", "category": "career", "title": "Career decision alternate",
            "content": "Synthetic user chose an operations role in 2021.",
            "memory_type": "personal_opinion", "source_type": "document",
            "source_ref": "SYN-SOURCE-002", "event_date_start": "2021",
            "recorded_at": "2027-01-02", "status": "confirmed"
        },
    ], commit=True)


def test_revision_preserves_old_record_and_creates_pending_new_version(tmp_path: Path):
    db = tmp_path / "revisions.sqlite"
    seed(db)
    result = revise_memory(
        db, "SYN-REV-001", revision_id="SYN-REV-003",
        expected_updated_at=None,
        changes={"content": "Synthetic user chose a product strategy role in 2021."},
        reason="Synthetic correction after source review",
    )
    assert result["new_memory_id"] == "SYN-REV-003"
    with connect_readonly(db) as con:
        old = dict(con.execute("SELECT * FROM memory_records WHERE memory_id='SYN-REV-001'").fetchone())
        new = dict(con.execute("SELECT * FROM memory_records WHERE memory_id='SYN-REV-003'").fetchone())
    assert old["content"] == "Synthetic user chose a product role in 2021."
    assert old["status"] == "superseded"
    assert old["is_current"] == 0
    assert new["content"] == "Synthetic user chose a product strategy role in 2021."
    assert new["status"] == "pending_review"
    assert new["memory_type"] == "needs_confirmation"
    assert new["supersedes_memory_id"] == "SYN-REV-001"
    assert new["source_ref"] == old["source_ref"]


def test_revision_requires_expected_version_and_rejects_stale_update(tmp_path: Path):
    db = tmp_path / "revisions.sqlite"
    seed(db)
    with pytest.raises(ValueError, match="(?i)stale"):
        revise_memory(
            db, "SYN-REV-001", revision_id="SYN-REV-004",
            expected_updated_at="2000-01-01",
            changes={"title": "Stale edit"},
        )
    with connect_readonly(db) as con:
        assert con.execute("SELECT COUNT(*) FROM memory_records").fetchone()[0] == 2


def test_revision_rejects_immutable_or_unknown_fields(tmp_path: Path):
    db = tmp_path / "revisions.sqlite"
    seed(db)
    with pytest.raises(ValueError, match="not editable"):
        revise_memory(
            db, "SYN-REV-001", revision_id="SYN-REV-005",
            changes={"memory_id": "replace-id"},
        )


def test_revision_rejects_empty_changes_and_duplicate_revision_id(tmp_path: Path):
    db = tmp_path / "revisions.sqlite"
    seed(db)
    with pytest.raises(ValueError, match="(?i)at least one"):
        revise_memory(db, "SYN-REV-001", revision_id="SYN-REV-006", changes={})
    with pytest.raises(ValueError, match="already exists"):
        revise_memory(
            db, "SYN-REV-001", revision_id="SYN-REV-002",
            changes={"title": "Duplicate ID"},
        )


def test_potential_conflicts_are_candidates_not_asserted_contradictions(tmp_path: Path):
    db = tmp_path / "revisions.sqlite"
    seed(db)
    conflicts = list_potential_conflicts(db)
    assert len(conflicts) == 1
    pair = conflicts[0]
    assert {pair["left"]["memory_id"], pair["right"]["memory_id"]} == {
        "SYN-REV-001", "SYN-REV-002"
    }
    assert pair["assessment"] == "requires_human_comparison"
    assert "not a confirmed contradiction" in pair["notice"]
