"""Authenticated encrypted SQLite backups using SQLite's online backup API."""
from __future__ import annotations

import hashlib
import os
from contextlib import closing
from pathlib import Path
import secrets
import sqlite3
import tempfile

_MAGIC = b"ATHENA1\x00"
_NONCE_BYTES = 12
_KEY_BYTES = 32


def _aesgcm():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as exc:
        raise RuntimeError("Install the security extra: pip install 'athena-personal-intelligence[security]'") from exc
    return AESGCM


def _validate_key(key: bytes) -> None:
    if not isinstance(key, bytes) or len(key) != _KEY_BYTES:
        raise ValueError("AES-256-GCM backup key must be exactly 32 bytes")


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _integrity_check(path: Path) -> None:
    from contextlib import closing

    with closing(sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True)) as con:
        result = con.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            raise ValueError(f"SQLite integrity check failed: {result}")
        violations = con.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise ValueError(f"SQLite foreign key check failed: {len(violations)} violation(s)")


def create_encrypted_backup(db_path: str | Path, backup_path: str | Path, key: bytes) -> dict:
    """Create an encrypted consistent snapshot. Existing backup paths are never overwritten."""
    _validate_key(key)
    source = Path(db_path).expanduser().resolve()
    destination = Path(backup_path).expanduser()
    if not source.is_file():
        raise FileNotFoundError(f"Database not found: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(f"Backup already exists; refusing to overwrite: {destination}")

    fd, snapshot_name = tempfile.mkstemp(prefix=".athena-snapshot-", suffix=".sqlite", dir=destination.parent)
    os.close(fd)
    snapshot = Path(snapshot_name)
    temp_output = None
    try:
        with closing(sqlite3.connect(source)) as src, closing(sqlite3.connect(snapshot)) as dst:
            src.backup(dst)
        _integrity_check(snapshot)
        plaintext = snapshot.read_bytes()
        nonce = secrets.token_bytes(_NONCE_BYTES)
        ciphertext = _aesgcm()(key).encrypt(nonce, plaintext, _MAGIC)
        payload = _MAGIC + nonce + ciphertext

        fd, temp_name = tempfile.mkstemp(prefix=".athena-encrypted-", dir=destination.parent)
        temp_output = Path(temp_name)
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temp_output, destination)
        except FileExistsError:
            raise FileExistsError(f"Backup already exists; refusing to overwrite: {destination}")
        return {"path": str(destination), "sha256": sha256_file(destination), "size_bytes": destination.stat().st_size}
    finally:
        snapshot.unlink(missing_ok=True)
        if temp_output is not None:
            temp_output.unlink(missing_ok=True)


def restore_encrypted_backup(backup_path: str | Path, destination_path: str | Path, key: bytes) -> dict:
    """Decrypt, validate, and restore to a new path without overwriting existing data."""
    _validate_key(key)
    backup = Path(backup_path).expanduser()
    destination = Path(destination_path).expanduser()
    if not backup.is_file():
        raise FileNotFoundError(f"Backup not found: {backup}")
    if destination.exists():
        raise FileExistsError(f"Restore destination already exists; refusing to overwrite: {destination}")
    payload = backup.read_bytes()
    header_length = len(_MAGIC) + _NONCE_BYTES
    if len(payload) <= header_length or not payload.startswith(_MAGIC):
        raise ValueError("Invalid ATHENA encrypted backup format")
    nonce = payload[len(_MAGIC):header_length]
    ciphertext = payload[header_length:]
    try:
        plaintext = _aesgcm()(key).decrypt(nonce, ciphertext, _MAGIC)
    except Exception as exc:
        raise ValueError("Unable to decrypt backup: wrong key or corrupted file") from exc

    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".athena-restore-", suffix=".sqlite", dir=destination.parent)
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(plaintext)
            handle.flush()
            os.fsync(handle.fileno())
        _integrity_check(temp_path)
        try:
            os.link(temp_path, destination)
        except FileExistsError:
            raise FileExistsError(f"Restore destination already exists; refusing to overwrite: {destination}")
        return {"path": str(destination), "sha256": sha256_file(destination), "size_bytes": destination.stat().st_size}
    finally:
        temp_path.unlink(missing_ok=True)
