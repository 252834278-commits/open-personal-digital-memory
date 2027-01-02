from pathlib import Path
import json

from opdm.archive.database import initialize_database
from opdm.cli import main


def test_copy_archive_cli_creates_new_verified_copy(tmp_path: Path, capsys):
    source = tmp_path / "source.sqlite"
    output = tmp_path / "copy.sqlite"
    initialize_database(source)
    result = main(["copy-archive", "--source", str(source), "--output", str(output)])
    payload = json.loads(capsys.readouterr().out)
    assert result == 0
    assert output.exists()
    assert payload["source_modified"] is False
    assert payload["integrity"] == "ok"
    assert payload["output_schema_version"] == "0.2.1"


def test_copy_archive_cli_does_not_overwrite_existing_output(tmp_path: Path, capsys):
    source = tmp_path / "source.sqlite"
    output = tmp_path / "copy.sqlite"
    initialize_database(source)
    output.write_text("preserve", encoding="utf-8")
    result = main(["copy-archive", "--source", str(source), "--output", str(output)])
    assert result == 2
    capsys.readouterr()
    assert output.read_text(encoding="utf-8") == "preserve"
