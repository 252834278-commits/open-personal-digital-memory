# v0.7 Core Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Port the generic, reusable v0.7 memory foundation into the public ATHENA package without copying personal records, private configuration, or repository history.

**Architecture:** Preserve the existing SQLite data model and conservative workflows while moving reusable logic into importable `src/opdm` modules. Keep command-line entry points thin, keep database initialization explicit, and use synthetic temporary databases in tests.

**Tech Stack:** Python 3.11+, SQLite (stdlib), pytest.

**Spec:** `docs/architecture/initialization-scope.md`, `docs/architecture/system-overview.md`

## Global Constraints

- Only generic source code and synthetic tests may be migrated.
- Do not copy any SQLite database, interview batch, real memory, private report, backup, credential, local path, or private Git history.
- Preserve dry-run-by-default behavior for imports and mutations.
- Never overwrite an existing memory ID.
- AI observations cannot be imported as confirmed.
- Query commands must open the database read-only.
- Unknown dates remain null.
- All writes use SQLite transactions and foreign-key checks.
- No external network calls or platform scraping in this migration.

## Review Focus

- Duplicate IDs inside a batch and IDs already in the database must be rejected.
- Malformed JSONL, invalid enum values, and missing required fields must fail with actionable errors.
- Read-only queries must not mutate the database.
- Invalid person/event links and duplicate links must be rejected.
- A failed import must roll back all inserted rows.
- Schema initialization must only target a new or empty database and must not overwrite an existing database.

---

### Task 1: Memory schema and database initialization

**Files:**
- Create: `src/opdm/archive/schema.sql`
- Create: `src/opdm/archive/database.py`
- Test: `tests/test_database.py`

- [ ] Test schema initialization creates the expected core tables and schema version.
- [ ] Test initialization refuses a database that already contains application tables.
- [ ] Implement explicit initialization and read-only connection helpers.
- [ ] Verify tests locally before moving to importer behavior.

### Task 2: Conservative memory importer

**Files:**
- Create: `src/opdm/archive/importer.py`
- Test: `tests/test_importer.py`

- [ ] Test JSONL validation, dry-run summary, successful commit, duplicate ID rejection, and rollback.
- [ ] Implement validation and transactional import using the existing v0.7 field model.
- [ ] Keep CLI optional and dry-run by default.

### Task 3: Read-only query layer

**Files:**
- Create: `src/opdm/archive/query.py`
- Test: `tests/test_query.py`

- [ ] Test stats, search, timeline, and single-record retrieval.
- [ ] Assert query connection is read-only and cannot modify records.
- [ ] Implement parameterized queries and bounded result limits.

### Task 4: People and life-event management

**Files:**
- Create: `src/opdm/archive/relations.py`
- Test: `tests/test_relations.py`

- [ ] Test preview-by-default, explicit commit, foreign-key validation, and duplicate-link rejection.
- [ ] Implement people/event CRUD operations and relationship links with audit logging.

### Task 5: Interview batch validation

**Files:**
- Create: `src/opdm/interview/validator.py`
- Test: `tests/test_interview_validator.py`

- [ ] Test required fields, allowed types/statuses, duplicate IDs, and JSONL export.
- [ ] Implement file validation without database access or database writes.

### Task 6: CLI compatibility and documentation

**Files:**
- Create: `src/opdm/cli.py`
- Modify: `README.md`
- Create: `docs/architecture/v0.7-migration.md`

- [ ] Expose commands for init, import, stats, search, timeline, show, and relationship management.
- [ ] Document migration from the old scripts without copying user data.
- [ ] Verify the public repository contains no personal data or secrets.

## Migration policy

The private v0.7 repository is a reference source for generic implementation only. Each migrated file must be reviewed and adapted into the public package. The public project must not import or depend on a user's personal database or private directory layout.
