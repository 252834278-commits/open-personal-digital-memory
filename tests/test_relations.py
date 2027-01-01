from pathlib import Path

import pytest

from opdm.archive.database import initialize_database
from opdm.archive.importer import import_records
from opdm.archive.relations import add_person, add_event, link_person, link_event, list_people


def setup_db(tmp_path: Path) -> Path:
    db = tmp_path / "test.sqlite"
    initialize_database(db)
    import_records(db, [{
        "memory_id": "SYN-MEM-003", "category": "family", "title": "Synthetic memory",
        "content": "Fictional test content.", "memory_type": "confirmed_fact",
        "source_type": "interview", "recorded_at": "2027-01-01"
    }], commit=True)
    return db


def test_person_add_is_preview_by_default(tmp_path: Path) -> None:
    db = setup_db(tmp_path)
    add_person(db, "SYN-PER-001", "Fictional person", "friend", commit=False)
    assert list_people(db) == []


def test_person_add_requires_commit_and_can_link(tmp_path: Path) -> None:
    db = setup_db(tmp_path)
    add_person(db, "SYN-PER-001", "Fictional person", "friend", commit=True)
    link_person(db, "SYN-MEM-003", "SYN-PER-001", role="mentioned", commit=True)
    assert len(list_people(db)) == 1


def test_duplicate_person_link_is_rejected(tmp_path: Path) -> None:
    db = setup_db(tmp_path)
    add_person(db, "SYN-PER-001", "Fictional person", "friend", commit=True)
    link_person(db, "SYN-MEM-003", "SYN-PER-001", role="mentioned", commit=True)
    with pytest.raises(ValueError, match="already exists"):
        link_person(db, "SYN-MEM-003", "SYN-PER-001", role="mentioned", commit=True)
