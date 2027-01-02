# Existing Archive Compatibility Check

## Purpose

Use this command before attempting to reuse an existing Personal Digital Memory v0.7 SQLite database with ATHENA.

\`\`\`bash
athena inspect-archive --db /path/to/personal_memory.sqlite
\`\`\`

Optionally save the report to a new file (the command refuses to overwrite):

\`\`\`bash
athena inspect-archive \\
  --db /path/to/personal_memory.sqlite \\
  --output ./private/archive-compatibility.json
\`\`\`

## What it checks

- Existing table names.
- Required and recommended columns in memory_records, sources, people, life_events and change_log.
- Row counts per recognized table.
- Schema version rows when present.
- SQLite integrity check.
- Foreign-key violations.

It does not read or output memory contents, names of people, post text, source content, credentials or secret values.

## Important safety behavior

- Opens the SQLite database in read-only/query-only mode.
- Does not migrate, rename, update, delete or insert anything.
- Does not copy the database.
- Does not upload the report.
- Does not automatically map fields or import records.

A result of \`ready_for_mapping\` means the required core memory columns are present and the SQLite integrity checks passed. It does **not** mean the archive is already safe to migrate or that all ATHENA features are compatible.

A result of \`needs_manual_mapping_or_repair\` means a maintainer must inspect the schema differences before designing an explicit migration.

## Next migration stage

After inspection, create a separate mapping proposal that documents:
- Source table and column.
- Target ATHENA table and column.
- Transformation rule.
- Handling for missing, ambiguous or conflicting values.
- Row counts before and after migration.
- A dry-run report.
- A rollback and restore plan.

Only after the mapping is reviewed should an import utility be implemented. Always work on a verified backup or a disposable copy, never on the only authoritative database.

## Sharing the report

The report contains schema metadata, table names, row counts and the local database path, but no record content. Remove or redact the local path before posting it publicly. Do not share the database itself.
