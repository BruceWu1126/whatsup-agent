# whatsup-agent

Ask a local LLM why your machine is slow, and get an answer grounded in real
measurements. `whatsup` gives an [Ollama](https://ollama.com) model one tool,
`system_probe(aspect)`, that reads memory, CPU load, disk usage and the
biggest processes through [psutil](https://github.com/giampaolo/psutil). The
model calls the tool, reads the numbers, and answers by quoting them.

Shape of a run (tool calls go to stderr, the answer to stdout; numbers depend on your machine):

```text
$ whatsup "why is my machine slow right now?"
[step 1] system_probe(aspect='memory') -> {"aspect": "memory", "total_gib": ..., "used_percent": ..., ...}
[step 1] system_probe(aspect='cpu') -> {"aspect": "cpu", "logical_cpus": ..., "load_1m": ..., ...}
<one to four sentences that quote those numbers and name the bottleneck>
```

It started as the `whatsup.sh` script of TFSD courses 1–2 and is now a
packaged, installable Python application built with **uv**.

## Requirements

| Tool | Why | Install |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) ≥ 0.11 | the build tool: Python version, dependencies, lock file, build, version | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| [Ollama](https://ollama.com/download) | runs the model locally (only for the LLM part; tests do not need it) | see link |
| a model with tool support | e.g. `qwen3.5:4b` (default) | `ollama pull qwen3.5:4b` |

You do **not** need to install Python: uv reads `.python-version` (3.12) and
downloads that interpreter if it is missing.

## Quick start

```bash
git clone https://github.com/YOUR-GITHUB-USERNAME/whatsup-agent.git
cd whatsup-agent
uv sync --locked                           # create .venv with the exact versions of uv.lock
uv run pytest                              # 11 tests, no Ollama server needed
uv run whatsup --probe memory              # one measurement, no LLM
uv run whatsup "why is my machine slow?"   # needs `ollama serve`
```

## How the build tool is used

Everything goes through uv and two files: `pyproject.toml` (what we want) and
`uv.lock` (what we got). Both are committed.

### 1. Dependency management

| Task | Command | Effect |
|---|---|---|
| add a runtime dependency | `uv add "psutil>=6,<8"` | writes the range into `[project.dependencies]`, resolves, updates `uv.lock` |
| add a development-only dependency | `uv add --dev pytest` | goes to `[dependency-groups].dev`, never into the wheel's metadata |
| remove a dependency | `uv remove <name>` | |
| install exactly the locked versions | `uv sync --locked` | fails if `uv.lock` no longer matches `pyproject.toml` |
| production install (no dev tools) | `uv sync --locked --no-dev` | |
| see the resolved tree | `uv tree` | |
| upgrade one package | `uv lock --upgrade-package ollama` | |

`pyproject.toml` declares *ranges* (`ollama>=0.5,<1`); `uv.lock` records the
*exact* version, source URL and SHA-256 hash of every direct and transitive
package, so `uv sync --locked` installs byte-identical dependencies on every
machine.

### 2. Compilation

Python is not compiled to machine code, so "compilation" here means two
things:

- **byte-compilation** of the sources to `.pyc`: `uv sync --locked --compile-bytecode`
  (the same flag works for `uv pip install`). A syntax error fails this step.
- **building** the sources into distributable artefacts with the `uv_build`
  backend declared in `[build-system]` (see *Packaging*). The backend version
  is pinned there, so every machine builds the same way.

### 3. Version management

The version is written **once**, in `pyproject.toml`. The program reads it
back from the installed metadata (`whatsup --version`), so the two can never
disagree.

```bash
uv version                          # print the current version: whatsup-agent 0.1.0
uv version --bump patch --dry-run   # show what 0.1.0 would become (0.1.1)
uv version --bump minor             # rewrite pyproject.toml and uv.lock: 0.2.0
```

Release procedure: bump, update `CHANGELOG.md`, commit, tag.

```bash
uv version --bump minor
git commit -am "Release 0.2.0" && git tag -s v0.2.0 -m "whatsup-agent 0.2.0"
git push --follow-tags
```

The project follows [Semantic Versioning](https://semver.org): patch for
fixes, minor for new backwards-compatible features, major for breaking
changes to the command-line interface.

### 4. Packaging

```bash
uv build
```

produces, in `dist/`:

- `whatsup_agent-<version>-py3-none-any.whl`: the **wheel**, a zip of the
  `whatsup` package plus metadata (`METADATA`, `entry_points.txt` declaring the
  `whatsup` command, `RECORD` with a hash per file, the `LICENSE`).
  `py3-none-any` means: any Python 3, no compiled extension, any OS.
- `whatsup_agent-<version>.tar.gz`: the **sdist** (source distribution).

Install the wheel as a standalone command, outside this project:

```bash
uv tool install dist/whatsup_agent-0.1.0-py3-none-any.whl
whatsup --version
```

### 5. Supply chain: audit and SBOM

The audit also runs in CI on every push (`.github/workflows/ci.yml`).

```bash
# audit the runtime dependencies against the PyPI / OSV advisory databases
uv export --locked --no-dev --no-emit-project --format requirements.txt -o requirements.txt
uvx pip-audit -r requirements.txt --disable-pip

# Software Bill of Materials (CycloneDX), with licences, from the production environment
uv sync --locked --no-dev
uvx --from cyclonedx-bom cyclonedx-py environment --pyproject pyproject.toml \
    --mc-type application --of JSON -o dist/sbom.cdx.json .venv/bin/python
```

## Build, test and run: summary

| What | Command |
|---|---|
| install dependencies | `uv sync --locked` |
| run the tests | `uv run pytest` |
| run the program | `uv run whatsup [QUESTION]` |
| one measurement, no LLM | `uv run whatsup --probe memory\|cpu\|disk\|processes` |
| build wheel + sdist | `uv build` |
| bump the version | `uv version --bump patch\|minor\|major` |

Options of `whatsup`: `-m/--model` (default `qwen3.5:4b`, or `$WHATSUP_MODEL`),
`--max-steps`, `--think on|off`, `-q/--quiet`, `-V/--version`. The Ollama
address comes from `$OLLAMA_HOST` (default `http://localhost:11434`).

## Project layout

```text
pyproject.toml        manifest: metadata, dependencies, build backend, tool config
uv.lock               lock file: exact versions + hashes (commit it)
.python-version       interpreter version uv uses (3.12)
src/whatsup/
  probe.py            system_probe(aspect): psutil measurements + the tool's JSON schema
  agent.py            the tool-calling loop around ollama.Client.chat
  cli.py              argparse command line, entry point `whatsup`
tests/                pytest; the agent is tested with a scripted fake client
.github/workflows/    CI: the same commands on every push
```

## License

MIT, see [LICENSE](LICENSE).
