# ATHENA Local Browser Interface

## Start

Install ATHENA in a Python 3.11+ environment, initialize a local database, then run:

\`\`\`bash
athena serve --db ./data/athena.sqlite --session ~/.athena/athena.chat.json
\`\`\`

Open the loopback URL printed by the command (default \`http://127.0.0.1:8765\`). Stop the server with Ctrl+C.

## Included in this first UI slice

- Local archive record count.
- Read-only keyword search.
- Nine-dimension interview progress, next-question selection, and pending-review answer capture.
- Social export preview for authorized Weibo and WeChat Moments JSON/JSONL/NDJSON files, followed by a separate explicit action to append items as `needs_confirmation` / `pending_review` memories. Repeated imports of the same source item are skipped.
- Evidence-based cognitive report view.
- Multi-turn AI Thinking Partner chat.
- Explicit consent checkbox for every model request.
- Evidence citations and unsupported citation warning.
- Local chat and interview session persistence.

## Network and privacy boundaries

- The server binds only to a loopback address; it refuses public/LAN bind hosts.
- It is not an internet-facing web application and has no user authentication. Do not proxy it, port-forward it, or expose it to a network.
- Requests with unexpected Host headers or cross-origin Origin headers are rejected to reduce DNS-rebinding and cross-site request risks.
- The browser page loads no external scripts, fonts, analytics, or assets.
- The SQLite archive is read-only for search and chat retrieval.
- The chat question, approved evidence excerpts, and recent conversation history are sent to the configured model only when the user checks the explicit consent box and submits.
- Configure \`ATHENA_LLM_BASE_URL\`, \`ATHENA_LLM_MODEL\`, and (for remote providers) \`ATHENA_LLM_API_KEY\` in the local shell before launching.
- Remote model endpoints must use HTTPS; HTTP is allowed only for localhost model servers.
- Chat sessions may contain sensitive personal content and are stored at the path supplied with \`--session\`. Keep them on the local device.

## Current limitations

This is a deliberately small first interface, not yet a complete desktop application. It does not include an onboarding wizard, graphical interview editor, memory approval queue, social import wizard, report visualizations, user accounts, or multi-user access.
