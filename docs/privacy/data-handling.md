# Data Handling and Privacy Principles

## Default data flow

Personal data is processed locally by default:

`Authorized source or user file -> local import staging -> validation -> user review -> local memory store`

The public source repository is not a personal-data synchronization service.

## Data classes

| Class | Examples | Default handling |
|---|---|---|
| Public project material | Source code, generic docs, synthetic fixtures | May be published |
| Personal source material | Interviews, posts, personal documents, media | Local-only |
| Derived personal records | Memory records, people, events, cognitive reports | Local-only |
| Secrets | Passwords, cookies, tokens, encryption keys | Never commit |
| Third-party personal data | Other people's private messages or identifying details | Exclude unless specifically authorized and lawful |

## Consent and scope

Before importing a source, the application should record:
- Source type and acquisition method.
- The user's authority to provide and process the data.
- Scope and visibility of the imported material.
- Collection and event timestamps where known.
- Whether media is included.
- Any limitations or omissions.

Do not assume that access to a platform account grants permission to collect every item visible through that account.

## Provenance and review

Every derived record should link to its source item or import batch. Preserve original wording where appropriate. AI-extracted facts, topics, relationships, and behavioral hypotheses must remain distinguishable from user-confirmed information.

New derived memories should enter a review state. Do not silently overwrite conflicts or promote AI interpretations to confirmed facts.

## Retention and deletion

The application should provide clear controls for:
- Reviewing imported data.
- Exporting user data in documented formats.
- Deleting selected source imports and derived records.
- Understanding what remains in backups and how backup retention works.

Deletion from an active database does not automatically remove older backups. The product must document this distinction.

## External services

If an optional model provider or hosted service is enabled, disclose:
- Which fields or source excerpts will be transmitted.
- The provider receiving the data.
- Whether the request is retained according to the provider's terms.
- How users can disable external processing.

No external transmission should be silently enabled.
