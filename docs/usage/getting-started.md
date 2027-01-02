# ATHENA Getting Started

## Requirements

- Python 3.11 or later.
- A local directory for the SQLite archive and private session files.
- Optional: an OpenAI-compatible model endpoint. ATHENA does not require a model to initialize or manage local memories.

## Install from source

\`\`\`bash
git clone https://github.com/sunday-up/open-personal-digital-memory.git
cd open-personal-digital-memory
git checkout feature/cli-backup-restore
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install -e ".[dev]"
\`\`\`

On Windows, activate the environment with \`.venv\\Scripts\\activate\`.

## Check the environment

\`\`\`bash
athena doctor
\`\`\`

The diagnostic command is read-only. It reports Python compatibility, optional encryption support, model configuration presence, and—if supplied—SQLite integrity.

## Create a local archive

\`\`\`bash
mkdir -p ./data ./private
athena init --db ./data/athena.sqlite
athena doctor --db ./data/athena.sqlite
athena stats --db ./data/athena.sqlite
\`\`\`

ATHENA refuses to initialize a database that already contains application tables. It never imports or overwrites personal records during initialization.

## Start the local browser interface

\`\`\`bash
athena serve --db ./data/athena.sqlite --session ./private/athena.chat.json
\`\`\`

Open the loopback URL printed in the terminal. The web server binds only to localhost/127.0.0.1 and rejects unexpected Host/Origin headers. Do not expose it through a reverse proxy, port forwarding, or LAN binding.

The interface includes:
- Memory statistics and read-only search.
- Nine-dimension interview progress and answer capture as pending-review candidates.
- Authorized social export preview and a separate explicit commit action to append pending-review memories.
- Evidence-based cognitive report view.
- Optional multi-turn AI chat with per-request model-processing consent.

## Optional AI provider

Set local environment variables for an OpenAI-compatible endpoint:

\`\`\`bash
export ATHENA_LLM_BASE_URL="https://provider.example/v1"
export ATHENA_LLM_MODEL="your-model"
export ATHENA_LLM_API_KEY="your-key"
\`\`\`

Do not put API keys in source files, command-line arguments, chat messages, or Git. Each chat request requires the user to explicitly authorize model processing in the UI or with the CLI flag.

## Important project status

The current feature branch is a development build. It is not yet a signed Mac application or one-click installer. Before using real personal records, test the workflow with synthetic data and create a verified encrypted backup. The graphical onboarding wizard, full review queue, report visualizations, and release packaging remain future work.


## Reuse an existing Personal Digital Memory archive

If you already have a v0.7 SQLite database, **do not run \`athena init\` against it**. First inspect it read-only:

\`\`\`bash
athena inspect-archive --db /path/to/personal_memory.sqlite
\`\`\`

This reports recognized tables, column compatibility, row counts and SQLite integrity without changing the database. It does not migrate or import records. Review the report and design an explicit field mapping before any migration. See [Archive Compatibility Check](../architecture/archive-compatibility.md).

Only use \`athena init\` when creating a separate, new archive at a path that does not contain your existing database.


### Troubleshooting: editable install says setup.py or setup.cfg is missing

This project uses a modern \`pyproject.toml\` build configuration. Older pip versions (for example pip 21.x) do not fully support editable installs through the PEP 660 interface and may report that \`setup.py\` or \`setup.cfg\` is missing even though \`pyproject.toml\` exists.

Inside the activated virtual environment, upgrade the build tools and retry:

\`\`\`bash
python -m pip install --upgrade pip setuptools wheel
python -m pip install -e .
\`\`\`

Then verify that the command is available:

\`\`\`bash
athena --help
\`\`\`

If the install still fails, capture the complete pip error output. Do not run archive inspection or migration commands until installation succeeds.
