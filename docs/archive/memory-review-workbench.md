# ATHENA Memory Review Workbench

## Purpose

The review workbench lets a person inspect and decide what happens to extracted memory candidates. Import and interview output remain pending until a person reviews them.

## Queue

The queue includes records with status:
- \`pending_review\`
- \`needs_clarification\`

It shows the memory ID, category, title, content, memory type, source type/reference, source context, event dates, recorded time, privacy level and confidence where present.

## Decisions

- **Confirm:** requires explicitly selecting \`confirmed_fact\` or \`personal_opinion\`. The memory status becomes \`confirmed\`, and the confirmation time is recorded.
- **Reject:** marks the candidate \`rejected\`. The original content is preserved.
- **Needs clarification:** marks the candidate \`needs_clarification\`. The original content is preserved.

AI observations cannot be confirmed as user facts or personal opinions. They must first be independently reviewed and rewritten or confirmed by the user through a separate process; this initial workbench does not promote them.

Every decision records the prior and resulting record snapshots, actor, action, time and optional reason in \`change_log\`. A decision must include the status currently displayed in the review queue. If another process has already changed the record, the stale decision is rejected instead of overwriting newer work.

## CLI

List pending candidates:

\`\`\`bash
athena review list --db ./data/athena.sqlite
\`\`\`

Confirm as a fact:

\`\`\`bash
athena review decide --db ./data/athena.sqlite \\
  --memory-id MEMORY-ID \\
  --decision confirm \\
  --expected-status pending_review \\
  --memory-type confirmed_fact \\
  --reason "Reviewed against the original source"
\`\`\`

Reject or request clarification with \`--decision reject\` or \`--decision clarify\`.

## Browser interface

The local UI provides a candidate selector, evidence display and separate Confirm / Needs clarification / Reject actions. Confirmation requires selecting the memory type. The UI does not edit original content in place.

## Limitations

The first version provides queue review and status decisions. It does not yet provide a rich side-by-side source viewer, field-level edit proposals, merge/conflict resolution UI, bulk review, or undo. Do not use bulk automation to confirm personal records.
