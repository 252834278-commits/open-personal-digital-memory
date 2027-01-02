"""Command-line interface for the ATHENA local archive."""
from __future__ import annotations

import argparse
import json
import os
import sys

from opdm.archive.compat import inspect_archive
from opdm.archive.integration import copy_compatible_archive
from opdm.archive.backup import create_encrypted_backup, restore_encrypted_backup
from opdm.archive.database import initialize_database, get_schema_version, migrate_database
from opdm.archive.importer import import_jsonl
from opdm.archive.query import get_memory, get_stats, get_timeline, search_memories
from opdm.archive.review import list_review_queue, review_memory
from opdm.archive.revisions import revise_memory, list_potential_conflicts
from opdm.archive.relations import (
    add_person, add_event, link_person, link_event, list_people, list_events
)
from opdm.ingestion.common import ingest_file, export_candidates
from opdm.cognitive.report import build_report_from_database
from opdm.thinking_partner.context import build_context_from_database, load_approved_records
from opdm.thinking_partner.provider import ask_with_provider
from opdm.thinking_partner.openai_compatible import OpenAICompatibleProvider
from opdm.thinking_partner.session import create_session, load_session as load_chat_session, save_session as save_chat_session, append_turn, history_for_prompt
from opdm.webapp import serve as serve_webapp
from opdm.doctor import run_diagnostics
from opdm.interview.engine import (new_session, get_progress, select_next_question, record_answer, update_dimension, load_session, save_session, STATUSES)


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

    copy_archive = sub.add_parser("copy-archive", help="Create a verified migrated copy of a compatible PDM archive; source remains untouched")
    copy_archive.add_argument("--source", required=True)
    copy_archive.add_argument("--output", required=True)

    inspect = sub.add_parser("inspect-archive", help="Inspect an existing archive read-only; no migration or import")
    inspect.add_argument("--db", required=True)
    inspect.add_argument("--output")

    doctor = sub.add_parser("doctor", help="Run read-only environment and database diagnostics")
    doctor.add_argument("--db")

    init = sub.add_parser("init", help="Initialize a new empty database")
    init.add_argument("--db", required=True)

    migrate = sub.add_parser("migrate", help="Apply known forward-only schema migrations")
    migrate.add_argument("--db", required=True)

    schema = sub.add_parser("schema-version", help="Show current database schema version")
    schema.add_argument("--db", required=True)

    revise = sub.add_parser("revise", help="Create a new pending-review version of a memory")
    revise.add_argument("--db", required=True)
    revise.add_argument("--memory-id", required=True)
    revise.add_argument("--revision-id", required=True)
    revise.add_argument("--changes-file", required=True)
    revise.add_argument("--expected-updated-at")
    revise.add_argument("--reason")

    conflicts = sub.add_parser("conflicts", help="List same-category overlapping-date candidates for human comparison")
    conflicts.add_argument("--db", required=True)
    conflicts.add_argument("--limit", type=int, default=200)

    review = sub.add_parser("review", help="Review pending memory candidates")
    review_sub = review.add_subparsers(dest="review_command", required=True)
    review_list = review_sub.add_parser("list", help="List pending review candidates")
    review_list.add_argument("--db", required=True)
    review_list.add_argument("--limit", type=int, default=200)
    review_decide = review_sub.add_parser("decide", help="Confirm, reject or request clarification")
    review_decide.add_argument("--db", required=True)
    review_decide.add_argument("--memory-id", required=True)
    review_decide.add_argument("--decision", choices=["confirm", "reject", "clarify"], required=True)
    review_decide.add_argument("--expected-status", choices=["pending_review", "needs_clarification"], required=True)
    review_decide.add_argument("--memory-type", choices=["confirmed_fact", "personal_opinion"])
    review_decide.add_argument("--reason")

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

    people = sub.add_parser("people", help="Manage people records")
    people_sub = people.add_subparsers(dest="people_command", required=True)
    people_list = people_sub.add_parser("list", help="List people")
    people_list.add_argument("--db", required=True)
    people_add = people_sub.add_parser("add", help="Add a person; preview by default")
    people_add.add_argument("--db", required=True)
    people_add.add_argument("--id", required=True)
    people_add.add_argument("--name", required=True)
    people_add.add_argument("--relationship", default="unknown")
    people_add.add_argument("--notes", default="")
    people_add.add_argument("--privacy", choices=["normal", "private", "sensitive"], default="private")
    people_add.add_argument("--commit", action="store_true")

    events = sub.add_parser("events", help="Manage life events")
    events_sub = events.add_subparsers(dest="events_command", required=True)
    events_list = events_sub.add_parser("list", help="List life events")
    events_list.add_argument("--db", required=True)
    events_add = events_sub.add_parser("add", help="Add an event; preview by default")
    events_add.add_argument("--db", required=True)
    events_add.add_argument("--id", required=True)
    events_add.add_argument("--title", required=True)
    events_add.add_argument("--description", default="")
    events_add.add_argument("--start")
    events_add.add_argument("--end")
    events_add.add_argument("--precision", choices=["exact_day", "month", "year", "life_stage", "unknown"], default="unknown")
    events_add.add_argument("--location", default="")
    events_add.add_argument("--source-ref", default="")
    events_add.add_argument("--commit", action="store_true")

    lp = sub.add_parser("link-person", help="Link a person to a memory; preview by default")
    lp.add_argument("--db", required=True)
    lp.add_argument("--memory-id", required=True)
    lp.add_argument("--person-id", required=True)
    lp.add_argument("--role", default="mentioned")
    lp.add_argument("--commit", action="store_true")

    le = sub.add_parser("link-event", help="Link an event to a memory; preview by default")
    le.add_argument("--db", required=True)
    le.add_argument("--memory-id", required=True)
    le.add_argument("--event-id", required=True)
    le.add_argument("--commit", action="store_true")

    ingest = sub.add_parser("ingest", help="Normalize an authorized social export to review-only JSONL")
    ingest.add_argument("--source", choices=["weibo", "wechat_moments"], required=True)
    ingest.add_argument("--input", required=True)
    ingest.add_argument("--output", required=True)
    ingest.add_argument("--confirm-authorized-source", action="store_true")

    thinking_context = sub.add_parser("thinking-context", help="Build a local evidence context pack without contacting a model")
    thinking_context.add_argument("--db", required=True)
    thinking_context.add_argument("--query", required=True)
    thinking_context.add_argument("--output", required=True)
    thinking_context.add_argument("--limit", type=int, default=12)
    thinking_context.add_argument("--max-chars", type=int, default=6000)

    web = sub.add_parser("serve", help="Start the loopback-only local browser interface")
    web.add_argument("--db", required=True)
    web.add_argument("--session", default="~/.athena/athena.chat.json")
    web.add_argument("--host", default="127.0.0.1", choices=["127.0.0.1", "localhost"])
    web.add_argument("--port", type=int, default=8765)

    chat = sub.add_parser("chat", help="Use an explicitly configured model with local approved memory context")
    chat_sub = chat.add_subparsers(dest="chat_command", required=True)
    chat_init = chat_sub.add_parser("init", help="Create a local private chat session")
    chat_init.add_argument("--session", required=True)
    chat_ask = chat_sub.add_parser("ask", help="Ask a question; question text is read from a file or stdin")
    chat_ask.add_argument("--db", required=True)
    chat_ask.add_argument("--session", required=True)
    chat_ask.add_argument("--question-file", default="-", help="Question text file; use - for stdin")
    chat_ask.add_argument("--base-url", default=os.environ.get("ATHENA_LLM_BASE_URL"))
    chat_ask.add_argument("--model", default=os.environ.get("ATHENA_LLM_MODEL"))
    chat_ask.add_argument("--allow-model-processing", action="store_true",
                          help="Explicitly authorize sending retrieved personal context to the configured model")
    chat_ask.add_argument("--max-context-chars", type=int, default=6000)
    chat_ask.add_argument("--history-turns", type=int, default=6)

    cognitive = sub.add_parser("cognitive-report", help="Build an evidence-linked cognitive report")
    cognitive.add_argument("--db", required=True)
    cognitive.add_argument("--output", required=True)
    cognitive.add_argument("--min-evidence", type=int, default=2)

    interview = sub.add_parser("interview", help="Manage a local nine-dimension interview session")
    interview_sub = interview.add_subparsers(dest="interview_command", required=True)

    interview_init = interview_sub.add_parser("init", help="Create a new local interview state file")
    interview_init.add_argument("--state", required=True)
    interview_init.add_argument("--session-id")
    interview_init.add_argument("--max-questions", type=int, default=10)

    interview_progress = interview_sub.add_parser("progress", help="Show interview coverage")
    interview_progress.add_argument("--state", required=True)

    interview_next = interview_sub.add_parser("next", help="Select one next interview question")
    interview_next.add_argument("--state", required=True)

    interview_answer = interview_sub.add_parser("answer", help="Record answer from standard input")
    interview_answer.add_argument("--state", required=True)
    interview_answer.add_argument("--dimension", required=True)
    interview_answer.add_argument("--question-id", required=True)
    interview_answer.add_argument("--prompted", action="store_true")
    interview_answer.add_argument("--event-date-start")
    interview_answer.add_argument("--event-date-end")

    interview_status = interview_sub.add_parser("set-status", help="Update a dimension review status")
    interview_status.add_argument("--state", required=True)
    interview_status.add_argument("--dimension", required=True)
    interview_status.add_argument("--status", choices=sorted(STATUSES), required=True)
    interview_status.add_argument("--reason")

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
        if args.command == "copy-archive":
            result = copy_compatible_archive(args.source, args.output)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == "inspect-archive":
            report = inspect_archive(args.db)
            rendered = json.dumps(report, ensure_ascii=False, indent=2)
            if args.output:
                output = os.path.expanduser(args.output)
                with open(output, "x", encoding="utf-8") as handle:
                    handle.write(rendered + "\n")
            print(rendered)
            return 0 if report["overall_status"] == "ready_for_mapping" else 1
        if args.command == "doctor":
            result = run_diagnostics(args.db)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result["status"] == "ok" else 1
        if args.command == "init":
            print(json.dumps({"database": str(initialize_database(args.db))}, ensure_ascii=False))
        elif args.command == "migrate":
            print(json.dumps(migrate_database(args.db), ensure_ascii=False, indent=2))
        elif args.command == "schema-version":
            print(json.dumps({"schema_version": get_schema_version(args.db)}, ensure_ascii=False))
        elif args.command == "revise":
            changes_path = os.path.expanduser(args.changes_file)
            with open(changes_path, encoding="utf-8") as handle:
                changes = json.load(handle)
            if not isinstance(changes, dict):
                raise ValueError("changes file must contain a JSON object")
            result = revise_memory(
                args.db, args.memory_id, revision_id=args.revision_id,
                expected_updated_at=args.expected_updated_at, changes=changes,
                reason=args.reason
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "conflicts":
            print(json.dumps(list_potential_conflicts(args.db, limit=args.limit), ensure_ascii=False, indent=2))
        elif args.command == "review" and args.review_command == "list":
            print(json.dumps(list_review_queue(args.db, limit=args.limit), ensure_ascii=False, indent=2))
        elif args.command == "review" and args.review_command == "decide":
            result = review_memory(
                args.db, args.memory_id, decision=args.decision,
                expected_status=args.expected_status, memory_type=args.memory_type,
                reason=args.reason
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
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
        elif args.command == "people" and args.people_command == "list":
            print(json.dumps(list_people(args.db), ensure_ascii=False, indent=2))
        elif args.command == "people" and args.people_command == "add":
            result = add_person(args.db, args.id, args.name, args.relationship,
                                notes=args.notes, privacy=args.privacy, commit=args.commit)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "events" and args.events_command == "list":
            print(json.dumps(list_events(args.db), ensure_ascii=False, indent=2))
        elif args.command == "events" and args.events_command == "add":
            result = add_event(args.db, args.id, args.title, description=args.description,
                               start=args.start, end=args.end, precision=args.precision,
                               location=args.location, source_ref=args.source_ref, commit=args.commit)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "link-person":
            result = link_person(args.db, args.memory_id, args.person_id, role=args.role, commit=args.commit)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "link-event":
            result = link_event(args.db, args.memory_id, args.event_id, commit=args.commit)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "ingest":
            if not args.confirm_authorized_source:
                raise PermissionError("Pass --confirm-authorized-source only if you are authorized to process this export")
            output = os.path.expanduser(args.output)
            if os.path.exists(output):
                raise FileExistsError(f"Output already exists; refusing to overwrite: {output}")
            batch = ingest_file(args.input, source_type=args.source, authorization_confirmed=True)
            export_candidates(batch, output)
            print(json.dumps({
                "source_type": batch.source_type,
                "source_file": batch.source_file,
                "candidate_count": len(batch.records),
                "review_status": "pending_review",
                "output": output
            }, ensure_ascii=False, indent=2))
        elif args.command == "serve":
            serve_webapp(args.db, args.session, host=args.host, port=args.port)
        elif args.command == "chat":
            if args.chat_command == "init":
                session_path = os.path.expanduser(args.session)
                save_chat_session(create_session(), session_path, overwrite=False)
                print(json.dumps({"session": session_path, "created": True}, ensure_ascii=False))
            elif args.chat_command == "ask":
                if not args.allow_model_processing:
                    raise PermissionError("Explicit consent required: allow_model_processing must be explicitly enabled with --allow-model-processing before personal context is sent to a model")
                if not args.base_url:
                    raise ValueError("Set --base-url or ATHENA_LLM_BASE_URL")
                if not args.model:
                    raise ValueError("Set --model or ATHENA_LLM_MODEL")
                question = sys.stdin.read() if args.question_file == "-" else open(
                    os.path.expanduser(args.question_file), encoding="utf-8"
                ).read()
                if not question.strip():
                    raise ValueError("Question is empty")
                session_state = load_chat_session(args.session)
                records = load_approved_records(args.db)
                provider = OpenAICompatibleProvider(
                    base_url=args.base_url,
                    model=args.model,
                    allow_model_processing=True,
                )
                result = ask_with_provider(
                    provider, records, question,
                    max_chars=args.max_context_chars,
                    conversation_history=history_for_prompt(
                        session_state, max_turns=args.history_turns
                    ),
                )
                citation_ids = [item["memory_id"] for item in result["citations"]]
                updated_session = append_turn(
                    session_state, question, result["answer"], citation_ids
                )
                save_chat_session(updated_session, args.session, overwrite=True)
                print(json.dumps({
                    "answer": result["answer"],
                    "citations": result["citations"],
                    "cited_memory_ids": result["cited_memory_ids"],
                    "unsupported_citations": result["unsupported_citations"],
                    "citation_validation_passed": result["citation_validation_passed"],
                    "evidence_status": result["evidence_status"],
                    "session_id": updated_session["session_id"],
                    "warning": None if result["citation_validation_passed"] else
                        "The model cited memory IDs that were not included in retrieved evidence."
                }, ensure_ascii=False, indent=2))
        elif args.command == "thinking-context":
            output = os.path.expanduser(args.output)
            if os.path.exists(output):
                raise FileExistsError(f"Output already exists; refusing to overwrite: {output}")
            pack = build_context_from_database(args.db, args.query, limit=args.limit, max_chars=args.max_chars)
            with open(output, "x", encoding="utf-8") as handle:
                json.dump(pack, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            print(json.dumps({"output": output, "evidence_status": pack["evidence_status"],
                              "citation_count": len(pack["citations"])}, ensure_ascii=False))
        elif args.command == "cognitive-report":
            output = os.path.expanduser(args.output)
            if os.path.exists(output):
                raise FileExistsError(f"Output already exists; refusing to overwrite: {output}")
            report = build_report_from_database(args.db, min_evidence=args.min_evidence)
            with open(output, "x", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            print(json.dumps({"report_id": report["report_id"], "output": output,
                              "models": len(report["models"])}, ensure_ascii=False))
        elif args.command == "interview":
            if args.interview_command == "init":
                state = new_session(session_id=args.session_id, max_questions=args.max_questions)
                save_session(state, args.state, overwrite=False)
                print(json.dumps({"session_id": state["session_id"], "state": os.path.expanduser(args.state)}, ensure_ascii=False))
            elif args.interview_command == "progress":
                print(json.dumps(get_progress(load_session(args.state)), ensure_ascii=False, indent=2))
            elif args.interview_command == "next":
                question = select_next_question(load_session(args.state))
                print(json.dumps(question, ensure_ascii=False, indent=2))
            elif args.interview_command == "answer":
                answer = sys.stdin.read()
                state = load_session(args.state)
                updated, candidate = record_answer(
                    state, dimension_id=args.dimension, question_id=args.question_id,
                    answer=answer, prompted=args.prompted,
                    event_date_start=args.event_date_start, event_date_end=args.event_date_end
                )
                save_session(updated, args.state, overwrite=True)
                print(json.dumps(candidate, ensure_ascii=False, indent=2))
            elif args.interview_command == "set-status":
                state = load_session(args.state)
                updated = update_dimension(state, args.dimension, args.status, reason=args.reason)
                save_session(updated, args.state, overwrite=True)
                print(json.dumps(get_progress(updated), ensure_ascii=False, indent=2))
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
