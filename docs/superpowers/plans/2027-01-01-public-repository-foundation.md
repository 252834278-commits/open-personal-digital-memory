# Public Repository Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Establish a privacy-safe public repository foundation and a minimal importable Python package.

**Architecture:** Keep a src-layout Python package with small domain namespaces for archive, interview, ingestion, knowledge, cognitive reporting, and the thinking partner. Keep platform ingestion behind adapters and document authorization/privacy constraints before implementing any source-specific behavior.

**Tech Stack:** Python 3.11+, setuptools, pytest (test extra only; no runtime dependencies in this slice).

**Spec:** `docs/architecture/initialization-scope.md`

## Global Constraints

- Public repository contains generic code, documentation, and synthetic fixtures only.
- No real personal data, social-media exports, SQLite databases, backups, reports, or credentials.
- No platform access-control bypass, credential collection, or unauthorized collection.
- No external AI calls or personal-data transmission.
- No license is selected in this slice.

## Review Focus

- Accidental personal identifiers in documentation or fixtures: use synthetic examples only.
- Secrets in files or configuration: ignore local environment and credential files.
- Misleading feature claims: clearly label planned capabilities.
- Platform-policy bypass: adapters must be authorized import interfaces, not circumvention tools.
- Unreviewed memory promotion: preserve pending-review and provenance boundaries.

---

### Task 1: Repository governance

**Files:**
- Create: `CONTRIBUTING.md`
- Create: `SECURITY.md`
- Create: `.gitignore`

- [ ] Add contribution rules requiring synthetic test data and privacy review.
- [ ] Add private vulnerability-reporting guidance without publishing exploit details.
- [ ] Ignore local secrets, databases, exports, backups, and generated artifacts.
- [ ] Review each file for personal data and credentials.

### Task 2: Architecture and privacy documentation

**Files:**
- Create: `docs/architecture/initialization-scope.md`
- Create: `docs/privacy/data-handling.md`
- Create: `docs/architecture/system-overview.md`

- [ ] Document system boundaries and the local-first data flow.
- [ ] Document consent, provenance, retention, and human-review requirements.
- [ ] Document the authorized import-only approach for social sources.
- [ ] Ensure no real personal examples are included.

### Task 3: Minimal Python package

**Files:**
- Create: `pyproject.toml`
- Create: `src/opdm/__init__.py`
- Create: `src/opdm/archive/__init__.py`
- Create: `src/opdm/interview/__init__.py`
- Create: `src/opdm/ingestion/__init__.py`
- Create: `src/opdm/ingestion/weibo/__init__.py`
- Create: `src/opdm/ingestion/wechat_moments/__init__.py`
- Create: `src/opdm/knowledge/__init__.py`
- Create: `src/opdm/cognitive/__init__.py`
- Create: `src/opdm/thinking_partner/__init__.py`
- Test: `tests/test_package_import.py`
- Create: `tests/fixtures/README.md`

- [ ] Define package metadata and a pytest development extra.
- [ ] Add minimal package namespaces without claiming feature implementation.
- [ ] Add a smoke test for package import and version metadata.
- [ ] Run the test suite in a Python environment before claiming it passes.

### Task 4: Final repository review

- [ ] Re-read the GitHub tree and all added files.
- [ ] Check for personal identifiers, credentials, database files, and social-media exports.
- [ ] Confirm README and docs consistently describe the repository as early-stage.
- [ ] Report any checks that could not be run because no local checkout is available.
