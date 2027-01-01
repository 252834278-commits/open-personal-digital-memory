# ATHENA System Overview

## Product layers

1. **Source layer:** life interviews, user-authored notes, personal documents, and user-authorized digital-trace files.
2. **Ingestion layer:** source-specific adapters, parsers, normalizers, validators, deduplication, and quality reports.
3. **Memory layer:** records, sources, people, events, relationships, and change history.
4. **Knowledge layer:** timelines, evidence links, and optional graph projections.
5. **Cognitive layer:** versioned hypotheses and reports with evidence, counterexamples, and uncertainty.
6. **Application layer:** personal Q&A, decision support, and reflection.

## Data flow

Raw source material is kept separate from normalized candidate records. Candidate records preserve provenance and are reviewed before entering the approved memory store.

## Source adapters

Adapters should implement a common import contract and must not own authentication secrets. They should accept user-provided files or a documented, authorized source interface.

- Weibo: begin with user-provided authorized exports or supported APIs.
- WeChat Moments: begin with user-assisted import of data the user is authorized to provide. Do not reverse-engineer private protocols or bypass device/account controls.

## Memory governance

The system distinguishes:
- Confirmed facts.
- Personal opinions.
- AI observations.
- Information requiring confirmation.

The system records event time separately from capture and record time. Unknown dates remain unknown. Corrections preserve history.

## Deployment model

The initial deployment target is a single-user local installation with a local SQLite database. Multi-device synchronization, hosted processing, and shared accounts are separate future designs and require their own threat model and tests.

## Non-goals for the initial foundation

- Automatic collection of private social content.
- Real-time synchronization of personal databases.
- Automatic personality diagnosis.
- Unreviewed promotion of AI-generated content.
- Cloud storage of raw personal records.
