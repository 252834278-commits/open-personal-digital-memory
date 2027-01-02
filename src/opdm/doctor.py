"""Read-only environment and archive diagnostics."""
from __future__ import annotations

import importlib.metadata
import os
import sqlite3
import sys
from pathlib import Path


def run_diagnostics(db_path: str | None = None) -> dict:
    checks = {
        "python_supported": sys.version_info >= (3, 11),
        "package_installed": True,
        "encryption_dependency_available": False,
        "model_endpoint_configured": bool(
            os.environ.get("ATHENA_LLM_BASE_URL") and os.environ.get("ATHENA_LLM_MODEL")
        ),
        "remote_model_key_available": bool(os.environ.get("ATHENA_LLM_API_KEY")),
    }
    try:
        version = importlib.metadata.version("open-personal-digital-memory")
    except importlib.metadata.PackageNotFoundError:
        version = "source-checkout"
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: F401
        checks["encryption_dependency_available"] = True
    except ImportError:
        pass

    database = {"path": str(Path(db_path).expanduser()) if db_path else None, "checked": False}
    if db_path:
        path = Path(db_path).expanduser()
        if path.is_file():
            try:
                with sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True) as con:
                    integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
                    foreign_keys = con.execute("PRAGMA foreign_key_check").fetchall()
                    tables = {
                        row[0] for row in con.execute(
                            "SELECT name FROM sqlite_master WHERE type='table'"
                        )
                    }
                    count = con.execute("SELECT COUNT(*) FROM memory_records").fetchone()[0] if "memory_records" in tables else None
                    database.update({
                        "checked": True,
                        "integrity": integrity,
                        "foreign_key_violations": len(foreign_keys),
                        "memory_count": count,
                    })
            except sqlite3.Error as exc:
                database.update({"checked": True, "error": str(exc)})
        else:
            database.update({"checked": True, "error": "database file not found"})

    errors = []
    if not checks["python_supported"]:
        errors.append("Python 3.11 or later is required")
    if database.get("error"):
        errors.append(database["error"])
    if database.get("integrity") not in (None, "ok"):
        errors.append("SQLite integrity check failed")
    if database.get("foreign_key_violations", 0):
        errors.append("SQLite foreign-key check found violations")

    return {
        "status": "needs_attention" if errors else "ok",
        "version": version,
        "checks": checks,
        "database": database,
        "errors": errors,
        "notes": [
            "Diagnostics are read-only.",
            "Model configuration checks report presence only and never reveal secret values.",
            "Remote model processing remains disabled unless the user explicitly opts in for a request.",
        ],
    }
