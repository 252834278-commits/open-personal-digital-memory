# CLI and encrypted backup guide

## Install

Python 3.11 or later is required.

```bash
python -m pip install -e ".[dev]"
```

The package exposes the `athena` command after installation.

## Initialize a new archive

```bash
athena init --db ./data/athena.sqlite
```

Initialization refuses a database that already contains application tables. It does not import any records.

## Schema version and upgrades

Check the current schema version:

```bash
athena schema-version --db ./data/athena.sqlite
```

Apply only known forward migrations:

```bash
athena migrate --db ./data/athena.sqlite
```

Migration commands refuse missing databases and schemas newer than the installed application. Back up the database before running migrations.

## Query

```bash
athena stats --db ./data/athena.sqlite
athena search --db ./data/athena.sqlite "keyword"
athena timeline --db ./data/athena.sqlite
athena show --db ./data/athena.sqlite SYN-MEM-001
```

All query commands use read-only SQLite connections.

## Import

```bash
athena import --db ./data/athena.sqlite --input ./reviewed-batch.jsonl
```

The default is dry-run. Review the output and input file. Only add `--commit` after explicit review and approval:

```bash
athena import --db ./data/athena.sqlite --input ./reviewed-batch.jsonl --commit
```

Existing memory IDs are never overwritten. AI observations cannot be imported with `confirmed` status.

## People and life events

List people or life events:

```bash
athena people list --db ./data/athena.sqlite
athena events list --db ./data/athena.sqlite
```

Add a person or event in preview mode first. Mutations require an explicit `--commit`:

```bash
athena people add --db ./data/athena.sqlite --id SYN-PER-001 --name "Example person" --relationship friend
athena people add --db ./data/athena.sqlite --id SYN-PER-001 --name "Example person" --relationship friend --commit

athena events add --db ./data/athena.sqlite --id SYN-EVT-001 --title "Example milestone"
athena events add --db ./data/athena.sqlite --id SYN-EVT-001 --title "Example milestone" --commit
```

Link existing records (preview by default):

```bash
athena link-person --db ./data/athena.sqlite --memory-id SYN-MEM-001 --person-id SYN-PER-001
athena link-event --db ./data/athena.sqlite --memory-id SYN-MEM-001 --event-id SYN-EVT-001
```

Add `--commit` only after reviewing the preview.

## Encrypted backup

Install the cryptography dependency (already included in the `dev` extra):

```bash
python -m pip install 'athena-personal-intelligence[security]'
```

Generate a 32-byte AES-256 key outside the repository. Store it in a password manager or another separate secure secret store. Do not put it in shell history, source files, issue reports, or the same location as the backup.

Set the key in the current shell session without writing it into the repository:

```bash
export ATHENA_BACKUP_KEY_HEX="$(python -c 'import secrets; print(secrets.token_hex(32))')"
athena backup --db ./data/athena.sqlite --output ./backups/athena-$(date +%Y%m%d-%H%M%S).athena
```

**Important:** Save the generated key in a separate secure location before relying on the backup. Losing the key makes the backup unrecoverable. Do not commit the key or backup to GitHub.

Restore to a new destination only:

```bash
athena restore --input ./backups/your-backup.athena --output ./restore-test/athena-restored.sqlite
```

The restore command refuses to overwrite an existing destination, authenticates/decrypts the backup, and checks SQLite integrity and foreign-key consistency before publishing the restored file.

## Format and limitations

- Backup encryption uses AES-256-GCM with a random nonce and authenticated format header.
- The key is supplied by the operator; ATHENA does not store or derive it.
- The current implementation reads the SQLite snapshot and encrypted payload into memory. Very large archives may require a future streaming format.
- Keep at least one encrypted backup separate from the working device and keep the key separately.
