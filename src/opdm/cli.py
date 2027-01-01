"""Command-line interface for the ATHENA local archive."""
from __future__ import annotations

import argparse
import json
import os
import sys

from opdm.archive.backup import create_encrypted_backup, restore_encrypted_backup
from opdm.archive.database import initialize_database
from opdm.archive.importer import import_jsonl
from opdm.archive.query import get_memory, get_stats, get_timeline, search_memories


def _key_from_environment() -> bytes:
    value = os.environ.get("ATHENA_BACKUP_KEY_HEX", "")
    try:
        key = bytes.fromhex(value)
    except ValueError as exc:
        raise ValueError("ATHENA_BACKUP_KEY_HEX must contain a 64-character hexadecimal key") from exc
    if len(key) != 32:
        raise ValueError("Set ATHENA_BACKUP_KEY_HEX to a 64-character hexadecimal AES-256 key")
    return key


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="athena", description="Local-first personal memory archive")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="Initialize a new empty database")
    init.add_argument("--db", required=True)

    stats = sub.add_parser("stats", help="Show memory statistics")
    stats.add_argument("--db", required=True)

    search = sub.add_parser("search", help="Search memories read-only")
    search.add_argument("--db", required=True)
    search.add_argument("keyword")
    search.add_argument("--category")
    search.add_argument("--status")
    search.add_argument("--limit", type=int, default=20)

    timeline = sub.add_parser("timeline", help="Show dated memories read-only")
    timeline.add_argument("--db", required=True)
    timeline.add_argument("--from-date")
    timeline.add_argument("--to-date")
    timeline.add_argument("--limit", type=int, default=100)

    show = sub.add_parser("show", help="Show one memory read-only")
    show.add_argument("--db", required=True)
    show.add_argument("memory_id")

    imp = sub.add_parser("import", help="Validate/import a JSONL batch; dry-run by default")
    imp.add_argument("--db", required=True)
    imp.add_argument("--input", required=True)
    imp.add_argument("--commit", action="store_true")

    backup = sub.add_parser("backup", help="Create an encrypted SQLite snapshot")
    backup.add_argument("--db", required=True)
    backup.add_argument("--output", required=True)

    restore = sub.add_parser("restore", help="Restore an encrypted snapshot to a new path")
    restore.add_argument("--input", required=True)
    restore.add_argument("--output", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            print(json.dumps({"database": str(initialize_database(args.db))}, ensure_ascii=False))
        elif args.command == "stats":
            print(json.dumps(get_stats(args.db), ensure_ascii=False, indent=2))
        elif args.command == "search":
            result = search_memories(args.db, args.keyword, category=args.category, status=args.status, limit=args.limit)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "timeline":
            result = get_timeline(args.db, from_date=args.from_date, to_date=args.to_date, limit=args.limit)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "show":
            result = get_memory(args.db, args.memory_id)
            if result is None:
                print("Memory not found", file=sys.stderr)
                return 1
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "import":
            result = import_jsonl(args.db, args.input, commit=args.commit)
            print(json.dumps(result.__dict__, ensure_ascii=False, indent=2))
        elif args.command == "backup":
            print(json.dumps(create_encrypted_backup(args.db, args.output, _key_from_environment()), ensure_ascii=False, indent=2))
        elif args.command == "restore":
            print(json.dumps(restore_encrypted_backup(args.input, args.output, _key_from_environment()), ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
