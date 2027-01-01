# Security Policy

## Supported versions

This project is in an early development stage. Security fixes are currently considered for the latest default-branch version.

## Reporting a vulnerability

Please do not publish credentials, personal data, exploit details, or an unpatched vulnerability in a public issue.

Use GitHub's private vulnerability reporting feature for this repository if it is enabled. If private reporting is unavailable, contact the repository maintainers through a private GitHub channel and provide only the minimum information needed to reproduce the issue.

## Sensitive data policy

Never include the following in issues, pull requests, logs, or test fixtures:

- Personal interviews or life-history records.
- Weibo or WeChat exports.
- SQLite databases or backups.
- Passwords, cookies, access tokens, API keys, or encryption keys.
- Personal identifiers or private information about third parties.

## Source adapter security

Source adapters must:
- Use only user-authorized data and supported access methods.
- Respect platform terms, privacy settings, and access controls.
- Avoid collecting credentials or session cookies.
- Avoid bypassing authentication, CAPTCHA, rate limits, or device security.
- Minimize data collection and document what is imported.
- Keep raw source data local by default.

## Data protection

- Encrypt backups where appropriate.
- Store recovery secrets separately from backup files.
- Redact personal data from logs.
- Make export and deletion behavior explicit.
- Do not send personal data to external model providers without clear user awareness and authorization.
