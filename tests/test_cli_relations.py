from pathlib import Path

from opdm.archive.database import initialize_database
from opdm.cli import main


def test_people_add_is_preview_by_default_and_listed_after_commit(tmp_path: Path, capsys) -> None:
    db = tmp_path / "people.sqlite"
    initialize_database(db)
    assert main(["people", "add", "--db", str(db), "--id", "SYN-PER-CLI-001",
                 "--name", "Fictional person", "--relationship", "friend"]) == 0
    assert '"dry_run": true' in capsys.readouterr().out
    assert main(["people", "list", "--db", str(db)]) == 0
    assert "Fictional person" not in capsys.readouterr().out

    assert main(["people", "add", "--db", str(db), "--id", "SYN-PER-CLI-001",
                 "--name", "Fictional person", "--relationship", "friend", "--commit"]) == 0
    capsys.readouterr()
    assert main(["people", "list", "--db", str(db)]) == 0
    assert "Fictional person" in capsys.readouterr().out


def test_events_add_and_list(tmp_path: Path, capsys) -> None:
    db = tmp_path / "events.sqlite"
    initialize_database(db)
    assert main(["events", "add", "--db", str(db), "--id", "SYN-EVT-CLI-001",
                 "--title", "Fictional milestone"]) == 0
    assert '"dry_run": true' in capsys.readouterr().out
    assert main(["events", "add", "--db", str(db), "--id", "SYN-EVT-CLI-001",
                 "--title", "Fictional milestone", "--commit"]) == 0
    capsys.readouterr()
    assert main(["events", "list", "--db", str(db)]) == 0
    assert "Fictional milestone" in capsys.readouterr().out


def test_link_person_requires_explicit_commit(tmp_path: Path, capsys) -> None:
    db = tmp_path / "links.sqlite"
    initialize_database(db)
    from opdm.archive.importer import import_records
    from opdm.archive.relations import add_person
    import_records(db, [{
        "memory_id": "SYN-MEM-CLI-001", "category": "life", "title": "Synthetic",
        "content": "Fictional content", "memory_type": "confirmed_fact",
        "source_type": "interview", "recorded_at": "2027-01-01"
    }], commit=True)
    add_person(db, "SYN-PER-CLI-002", "Fictional person", "friend", commit=True)

    assert main(["link-person", "--db", str(db), "--memory-id", "SYN-MEM-CLI-001",
                 "--person-id", "SYN-PER-CLI-002"]) == 0
    assert '"dry_run": true' in capsys.readouterr().out
    assert main(["link-person", "--db", str(db), "--memory-id", "SYN-MEM-CLI-001",
                 "--person-id", "SYN-PER-CLI-002", "--commit"]) == 0
    assert '"dry_run": false' in capsys.readouterr().out
