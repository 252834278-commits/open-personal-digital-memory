from pathlib import Path

from opdm.archive.database import initialize_database
from opdm.cli import main


def test_cli_init_and_stats(tmp_path: Path, capsys) -> None:
    db = tmp_path / 'cli.sqlite'
    assert main(['init', '--db', str(db)]) == 0
    assert main(['stats', '--db', str(db)]) == 0
    output = capsys.readouterr().out
    assert 'total_memories' in output


def test_cli_search_returns_nonzero_for_missing_database(tmp_path: Path) -> None:
    missing = tmp_path / 'missing.sqlite'
    assert main(['stats', '--db', str(missing)]) == 2
