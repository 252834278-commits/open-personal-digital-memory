# Initial Repository Foundation

## Goal

Establish a privacy-safe, maintainable public foundation for ATHENA Personal Intelligence (ATHENA), so contributors can understand the architecture and begin development without exposing any real user's personal information.

## Scope of this slice

- Document the system boundaries and data flow.
- Define privacy, authorization, provenance, and review requirements.
- Add contribution and security reporting guidance.
- Add a minimal Python package configuration.
- Add importable package namespaces for the planned modules.
- Add a synthetic-only test fixture policy and a minimal package smoke test.

## Explicitly out of scope

- Importing or copying code from any private personal repository.
- Importing real interviews, memories, social-media exports, SQLite databases, backups, or reports.
- Implementing Weibo or WeChat collection logic.
- Bypassing login, CAPTCHA, privacy controls, rate limits, or platform access restrictions.
- Connecting to external AI providers or transmitting personal data.
- Selecting a software license without maintainer approval.
- Implementing database migrations, sync, or a user interface.

## Architecture decisions

1. Local-first: the user's authoritative personal data remains on the user's device by default.
2. Public repository hygiene: only generic source code, documentation, and synthetic fixtures belong here.
3. Source adapters are modular and must document their lawful, authorized access method.
4. WeChat Moments starts with user-assisted import of data the user is authorized to export or provide.
5. All ingested content preserves provenance and enters review before it can become an approved memory.
6. AI interpretations remain distinguishable from user statements and confirmed facts.

## Acceptance criteria

- The repository contains no real personal data or credentials.
- The Python package has a clear source layout and can be imported.
- Privacy and contribution requirements are documented.
- README claims distinguish planned capabilities from implemented capabilities.
- No live scraping or account interaction is introduced in this slice.
