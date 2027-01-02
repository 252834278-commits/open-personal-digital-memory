# ATHENA AI Thinking Partner CLI

## Overview

ATHENA now provides an optional multi-turn CLI chat path for OpenAI-compatible chat-completions endpoints. It is disabled unless the user explicitly opts in for each model-processing invocation.

## Privacy boundary

- SQLite is opened read-only.
- Only current records with \`status=confirmed\` and \`memory_type\` in \`confirmed_fact\` or \`personal_opinion\` are eligible for retrieval.
- Pending, rejected, superseded, needs-confirmation, and AI-observation records are excluded.
- The question, retrieved evidence excerpts, and bounded recent conversation history are sent to the configured model endpoint only after \`--allow-model-processing\` is supplied.
- Remote endpoints must use HTTPS. HTTP is accepted only for localhost/loopback model servers.
- Remote API credentials are read from \`ATHENA_LLM_API_KEY\`; do not place credentials in command arguments, config files, or this repository.
- The endpoint and model can be supplied through \`ATHENA_LLM_BASE_URL\` and \`ATHENA_LLM_MODEL\`, or CLI flags.
- Local chat sessions contain private questions and answers. Keep them on the user's device; they are excluded by \`.gitignore\`.

The explicit consent flag is required on every \`chat ask\` call. ATHENA does not silently send personal context to a model.

## Configure

For a remote OpenAI-compatible endpoint:

\`\`\`bash
export ATHENA_LLM_BASE_URL="https://your-provider.example/v1"
export ATHENA_LLM_MODEL="your-model-name"
export ATHENA_LLM_API_KEY="set-this-in-your-shell-secret-manager"
\`\`\`

For a local OpenAI-compatible endpoint, use a loopback URL such as \`http://127.0.0.1:1234/v1\`. No API key is required by ATHENA for loopback addresses (your local server may have its own auth configuration).

## Start a local chat session

\`\`\`bash
athena chat init --session ./private/athena.chat.json
\`\`\`

## Ask a question

The question is read from standard input to avoid putting personal question text in shell history:

\`\`\`bash
printf '%s' 'How do my past career choices relate to my stated priorities?' | \\
  athena chat ask \\
    --db ./data/athena.sqlite \\
    --session ./private/athena.chat.json \\
    --question-file - \\
    --allow-model-processing
\`\`\`

For every call, \`--allow-model-processing\` explicitly authorizes sending the current question, retrieved approved evidence, and recent conversation history to the configured endpoint. Omit it to keep all processing local; the command will refuse to call the provider.

## Citation checks

The response includes:
- Retrieved evidence references.
- Memory IDs cited by the model in square brackets.
- Citation IDs not present in the retrieved evidence.
- A boolean \`citation_validation_passed\`.

This is a basic ID membership check, not proof that each natural-language claim is semantically supported. Review answers before relying on them.

## Multi-turn behavior

The local session stores question, answer, citation IDs, and timestamps. The last six turns are included by default. Use \`--history-turns\` to change the prompt history window (1–20).

Session writes are atomic. Do not store chat session files in a public repository or shared cloud folder unless you intentionally accept that privacy risk.
