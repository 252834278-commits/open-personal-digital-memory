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


## Append-only revisions

When a confirmed or pending record needs correction, do not overwrite it. Create a new revision candidate:

1. The original record is marked \`superseded\` and \`is_current=0\`.
2. A new record is inserted with a new memory ID, \`supersedes_memory_id\` pointing to the original, \`memory_type=needs_confirmation\`, and \`status=pending_review\`.
3. The original source reference and provenance fields are carried forward.
4. Both sides of the change are recorded in \`change_log\`.
5. If an \`expected_updated_at\` value is supplied, stale edits are rejected.

Example change file (keep it private if it contains personal information):

\`\`\`json
{
  "content": "Corrected wording based on the original source",
  "event_date_start": "2021"
}
\`\`\`

Create the revision:

\`\`\`bash
athena revise --db ./data/athena.sqlite \\
  --memory-id ORIGINAL-MEMORY-ID \\
  --revision-id NEW-MEMORY-ID \\
  --changes-file ./private/revision.json \\
  --reason "Corrected after checking the source"
\`\`\`

The new version must go through the normal review queue before it can become confirmed.

## Potential conflict candidates

\`\`\`bash
athena conflicts --db ./data/athena.sqlite
\`\`\`

The first conflict candidate finder only groups confirmed/current records in the same category whose known event-date ranges overlap. This is a review aid, not a semantic contradiction detector. It does not decide which statement is true, and it does not modify either record. Unknown dates are not guessed.
