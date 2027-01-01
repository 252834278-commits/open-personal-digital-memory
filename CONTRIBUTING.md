# Contributing to ATHENA

Thank you for your interest in contributing.

## Before contributing

- Read the project README and SECURITY.md.
- Discuss substantial architectural changes before implementation.
- Keep pull requests focused and explain the user-facing behavior.
- Add tests for parsing, validation, data handling, and failure cases.

## Privacy rules

- Use synthetic or generated data in tests, screenshots, examples, and documentation.
- Never submit real personal interviews, social-media exports, personal databases, backups, private reports, or third-party personal information.
- Never commit passwords, access tokens, cookies, API keys, encryption keys, or local credential files.
- Do not add code that bypasses authentication, CAPTCHA, privacy settings, access controls, or platform rate limits.
- Every source adapter must document the lawful and authorized method by which the user obtains the data.
- Preserve provenance and make user review explicit before derived content is promoted to an approved memory.

## Development expectations

- Keep source adapters independent from the memory core.
- Prefer small, typed, testable functions.
- Include tests using synthetic fixtures only.
- Document limitations and unsupported source formats.
- Do not describe planned functionality as implemented.
- Do not add a runtime dependency without explaining why it is needed.

## Pull requests

Include:
1. Purpose and scope.
2. Summary of behavior changes.
3. Tests run and their results.
4. Privacy/security impact.
5. Any migration or compatibility notes.

A contribution must not include private user data in its commit history.
