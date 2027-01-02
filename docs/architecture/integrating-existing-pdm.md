# Integrating an Existing Personal Digital Memory Archive

## Goal

Reuse an existing local Personal Digital Memory SQLite archive without changing the original database. ATHENA's integration path is copy-first: inspect the source, create a separate copy, apply only a supported forward migration to that copy, and verify row-level digests and database integrity.

## Known compatibility target

The initial copy adapter supports the PDM/ATHENA relational schema family with schema versions \`0.2.0\` and \`0.2.1\`. It requires the nine core tables and their expected columns:

- \`memory_records\`
- \`sources\`
- \`people\`
- \`memory_people\`
- \`life_events\`
- \`event_memories\`
- \`media_assets\`
- \`change_log\`
- \`schema_version\`

Additional tables are retained in the copied database, but the importer does not reinterpret their contents. Unknown schema versions or missing required columns are rejected; no best-guess mapping is attempted.

## Step 1: Read-only inspection

Run against the original database:

\`\`\`bash
athena inspect-archive \\
  --db "$HOME/Personal-Digital-Memory/DATABASE/personal_memory.sqlite"
\`\`\`

Check \`copy_integration.status\`:
- \`compatible\`: the strict copy adapter recognizes the required schema and version.
- \`needs_mapping_or_repair\`: stop. Do not run the copy command; prepare an explicit mapping or repair plan first.

The inspection does not output memory content and does not modify the source. Redact the local path before sharing the report.

## Step 2: Create a separate integrated copy

Only if the inspection says \`compatible\`:

\`\`\`bash
mkdir -p "$HOME/Personal-Digital-Memory/EXPORTS"
athena copy-archive \\
  --source "$HOME/Personal-Digital-Memory/DATABASE/personal_memory.sqlite" \\
  --output "$HOME/Personal-Digital-Memory/EXPORTS/athena-integrated.sqlite"
\`\`\`

The output path must not already exist. The source database is opened read-only. ATHENA uses SQLite's online backup API to create a consistent copy, applies the 0.2.0 → 0.2.1 migration only to the copy, then validates:
- SQLite \`integrity_check\`.
- Foreign-key integrity.
- Per-table row counts.
- SHA-256 row digests for every table except \`schema_version\` (which changes only to record the new schema version).

The output is published only after validation. Existing output files are never overwritten.

## Step 3: Verify the result

\`\`\`bash
athena doctor --db "$HOME/Personal-Digital-Memory/EXPORTS/athena-integrated.sqlite"
athena stats --db "$HOME/Personal-Digital-Memory/EXPORTS/athena-integrated.sqlite"
athena schema-version --db "$HOME/Personal-Digital-Memory/EXPORTS/athena-integrated.sqlite"
\`\`\`

Compare the counts with the original archive inspection report. Keep the original database and its existing backups unchanged.

## Important limitations

- This procedure creates a separate compatible ATHENA database copy; it does not replace the original PDM database.
- It does not merge Markdown life profiles, interview JSON/JSONL batches, social raw data, or media files into the SQLite database.
- It does not upload data to GitHub or a model provider.
- It does not infer mappings for unknown schema versions.
- It has not yet been executed against the user's actual Mac database. Run it on the local Mac only after reviewing the read-only inspection output.
