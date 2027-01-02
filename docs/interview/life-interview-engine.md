# ATHENA Life Interview Engine

## Overview

The interview engine provides a transparent, local-first state machine for a nine-dimension life interview. It does not call an external model provider. Applications may use a language model to help formulate follow-up questions, but the session state, coverage labels, and candidate records remain inspectable and user-controlled.

## Nine dimensions

- Basic profile
- Career and work
- Family and relationships
- Personality and behavior
- Thinking patterns and decisions
- Lifestyle
- Values
- Life events
- Future plans

Each dimension includes a stage-level completion criterion and one initial core question. The initial question set is a starting point, not a permanent assessment of the participant.

## Coverage states

- `not_covered`: no usable material collected yet.
- `has_clues`: some relevant material exists.
- `needs_detail`: important details remain missing.
- `stage_sufficient`: enough material for the current interview stage.
- `deferred`: the participant chose not to explore this topic now.
- `material_unavailable`: the necessary source material cannot currently be accessed.

Coverage is not a quality score or a percentage of how completely a person is understood. Deferred and unavailable topics are reported separately from completed topics.

## Local CLI workflow

Create a local session file:

```bash
athena interview init --state ./private/interview-session.json --max-questions 10
```

Show coverage:

```bash
athena interview progress --state ./private/interview-session.json
```

Get one next question:

```bash
athena interview next --state ./private/interview-session.json
```

Record the answer through standard input, rather than placing private text in shell command arguments:

```bash
printf '%s' 'Your answer goes here' | athena interview answer \
  --state ./private/interview-session.json \
  --dimension career \
  --question-id career.core
```

Use `--prompted` if the answer was given after a follow-up prompt. The default is unprompted.

Mark a topic deferred or stage-sufficient:

```bash
athena interview set-status --state ./private/interview-session.json \
  --dimension relationships --status deferred --reason 'Participant chose to defer'

athena interview set-status --state ./private/interview-session.json \
  --dimension career --status stage_sufficient
```

## Memory candidate governance

Every answer creates a candidate with:
- A temporary candidate ID, not a formal memory ID.
- Original expression and the question context.
- Whether the answer was prompted.
- Recording timestamp.
- Optional event dates; unknown dates remain null.
- `memory_type=needs_confirmation` and `status=pending_review`.

Candidates are stored in the local interview session file. They are not automatically inserted into the SQLite archive, assigned permanent memory IDs, or promoted to confirmed facts.

## Privacy

Interview state files can contain highly personal information. Keep them in local private storage, exclude them from Git, backups shared with others, and public issue reports. Do not commit real interview sessions to this repository.
