from pathlib import Path
import sqlite3

import pytest

from opdm.archive.database import initialize_database, connect_readonly
from opdm.archive.backup import create_encrypted_backup, restore_encrypted_backup, sha256_file


KEY = bytes(range(32))


def test_encrypted_backup_restores_identical_database(tmp_path: Path) -> None:
    db = tmp_path / 'source.sqlite'
    initialize_database(db)
    with sqlite3.connect(db) as con:
        con.execute("INSERT INTO sources(source_id,source_type,source_name,collected_at) VALUES('SYN-SRC-1','document','Synthetic','2027-01-01')")
    backup = tmp_path / 'archive.athena'
    result = create_encrypted_backup(db, backup, KEY)
    restored = tmp_path / 'restored.sqlite'
    restore_encrypted_backup(backup, restored, KEY)
    assert result['sha256'] == sha256_file(backup)
    with connect_readonly(restored) as con:
        assert con.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        assert con.execute('SELECT COUNT(*) FROM sources').fetchone()[0] == 1


def test_backup_refuses_to_overwrite_existing_file(tmp_path: Path) -> None:
    db = tmp_path / 'source.sqlite'
    initialize_database(db)
    backup = tmp_path / 'archive.athena'
    backup.write_bytes(b'keep')
    with pytest.raises(FileExistsError):
        create_encrypted_backup(db, backup, KEY)
    assert backup.read_bytes() == b'keep'


def test_restore_rejects_wrong_key_and_preserves_destination(tmp_path: Path) -> None:
    db = tmp_path / 'source.sqlite'
    initialize_database(db)
    backup = tmp_path / 'archive.athena'
    create_encrypted_backup(db, backup, KEY)
    destination = tmp_path / 'restored.sqlite'
    with pytest.raises(ValueError, match='decrypt'):
        restore_encrypted_backup(backup, destination, b'x' * 32)
    assert not destination.exists()


def test_backup_requires_32_byte_key(tmp_path: Path) -> None:
    db = tmp_path / 'source.sqlite'
    initialize_database(db)
    with pytest.raises(ValueError, match='32 bytes'):
        create_encrypted_backup(db, tmp_path / 'archive.athena', b'short')
