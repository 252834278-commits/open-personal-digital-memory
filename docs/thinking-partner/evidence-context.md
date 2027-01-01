# ATHENA Thinking Partner: Evidence Context and Provider Boundary

## What is implemented

The initial Thinking Partner foundation has two separate parts:

1. Local evidence retrieval and context packing.
2. An optional provider protocol that must be explicitly supplied by the application.

The project does not enable a hosted model provider by default and this module does not make network requests.

## Evidence eligibility

Only records that are:
- `status=confirmed`
- `is_current=1`
- `memory_type=confirmed_fact` or `personal_opinion`

can be returned as approved personal evidence.

AI observations, pending records, superseded records, rejected records and records requiring confirmation are excluded.

Retrieval currently uses simple lexical term overlap. It is intentionally deterministic and lightweight; it is not semantic search and should not be described as such.

Every result retains its memory ID, source type/reference, source context, memory type and known dates. A context pack has a configurable character budget and an explicit evidence status.

## Local context command

```bash
athena thinking-context \
  --db ./data/athena.sqlite \
  --query "career family trade-offs" \
  --output ./private/context-pack.json
```

The command opens SQLite read-only and refuses to overwrite an existing output file. The resulting context pack may contain personal excerpts; keep it local and do not commit it.

## Optional provider interface

Applications may implement the `ThinkingProvider` protocol and explicitly pass an instance to `ask_with_provider(provider, records, question)`.

The provider receives a system instruction and a user message containing only the approved evidence context retrieved for that question. The application is responsible for provider selection, user disclosure, credentials, transport security, and data-processing settings.

No provider is instantiated or called automatically by the CLI.

## Response governance

A provider response is returned with the exact retrieved citation list and evidence status. The caller should:
- Require memory-ID citations for personal claims.
- Distinguish facts from opinions.
- State when evidence is missing or conflicting.
- Avoid presenting AI observations as confirmed facts.
- Avoid inferring motives or stable traits from sparse evidence.
- Preserve the user's final decision authority.

The first version does not yet validate citation correctness in generated prose, perform semantic retrieval, maintain chat history, or implement a graphical chat interface.
