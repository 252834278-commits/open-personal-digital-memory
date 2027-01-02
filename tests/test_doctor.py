from pathlib import Path

from opdm.archive.database import initialize_database
from opdm.cli import main
from opdm.doctor import run_diagnostics


def test_doctor_reports_database_integrity_without_mutation(tmp_path: Path):
    db = tmp_path / "doctor.sqlite"
    initialize_database(db)
    before = db.read_bytes()
    result = run_diagnostics(str(db))
    assert result["status"] == "ok"
    assert result["database"]["integrity"] == "ok"
    assert result["database"]["memory_count"] == 0
    assert db.read_bytes() == before


def test_doctor_reports_missing_database_as_attention(tmp_path: Path):
    result = run_diagnostics(str(tmp_path / "missing.sqlite"))
    assert result["status"] == "needs_attention"
    assert "database file not found" in result["errors"]


def test_doctor_cli_prints_diagnostics(tmp_path: Path, capsys):
    db = tmp_path / "doctor-cli.sqlite"
    initialize_database(db)
    assert main(["doctor", "--db", str(db)]) == 0
    assert '"status": "ok"' in capsys.readouterr().out
