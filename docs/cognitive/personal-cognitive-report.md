# ATHENA Personal Cognitive Report

## Purpose

The first cognitive-report implementation is an evidence assembly and governance layer. It is deliberately not an automated personality assessment or an LLM-generated life interpretation.

It groups approved archive records into five review domains:

1. Life experience.
2. Personality and behavior.
3. Thinking and decisions.
4. Values and motivation.
5. Goals and development.

## Evidence policy

Only current records with `status=confirmed` and `memory_type` equal to `confirmed_fact` or `personal_opinion` can appear as approved evidence.

- Pending, rejected, superseded, and needs-confirmation records are excluded from approved evidence.
- AI observations are listed separately under `ai_observations_pending_review`.
- Each evidence item retains its memory ID, type, source type, source reference, source context, and known dates.
- Unknown dates remain null.
- Records that do not map to one of the five domains are listed separately.
- A domain with fewer than the configured minimum number of approved records is marked `insufficient_evidence` and receives no summary.
- Even when evidence is sufficient, the initial engine does not generate a psychological or causal conclusion. A later analysis layer must cite evidence, counterexamples, alternative explanations, and uncertainty, and remain subject to user review.

A record may support more than one domain where the category mapping intentionally overlaps. This is an evidence index, not an assumption that the domains are independent.

## Generate a report

```bash
athena cognitive-report \
  --db ./data/athena.sqlite \
  --output ./reports/cognitive-report.json
```

The command:
- Opens the database in SQLite read-only mode.
- Does not modify archive records or the database.
- Refuses to overwrite an existing report file.
- Writes a local JSON report containing evidence references and review flags.

Use `--min-evidence N` to change the minimum approved record count required to mark a domain as evidence-available. This threshold does not imply statistical validity or psychological certainty.

## Privacy

Cognitive reports can contain sensitive personal information through their evidence excerpts and source references. Keep generated reports in local private storage. Do not commit real reports to this public repository or attach them to public issues.
