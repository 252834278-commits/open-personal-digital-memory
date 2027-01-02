from pathlib import Path
import json
import sqlite3

from opdm.cli import main


def test_inspect_archive_cli_outputs_read_only_report(tmp_path: Path, capsys):
    db = tmp_path / "inspect-cli.sqlite"
    with sqlite3.connect(db) as con:
        con.execute("""
            CREATE TABLE memory_records (
                memory_id TEXT, category TEXT, title TEXT, content TEXT,
                memory_type TEXT, source_type TEXT, recorded_at TEXT, status TEXT
            )
        """)
        con.execute("INSERT INTO memory_records VALUES ('SYN-CLI-001','career','Title','Content','confirmed_fact','interview','2021','confirmed')")
    before = db.read_bytes()
    result = main(["inspect-archive", "--db", str(db)])
    output = json.loads(capsys.readouterr().out)
    assert result == 0
    assert output["database"]["memory_records"] == 1
    assert output["migration_policy"] == "inspect_only_no_data_changes"
    assert db.read_bytes() == before


def test_inspect_archive_cli_does_not_overwrite_report(tmp_path: Path, capsys):
    db = tmp_path / "inspect-cli.sqlite"
    output = tmp_path / "report.json"
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE memory_records (memory_id TEXT, category TEXT, title TEXT, content TEXT, memory_type TEXT, source_type TEXT, recorded_at TEXT, status TEXT)")
    output.write_text("keep", encoding="utf-8")
    result = main(["inspect-archive", "--db", str(db), "--output", str(output)])
    assert result == 2
    capsys.readouterr()
    assert output.read_text(encoding="utf-8") == "keep"
