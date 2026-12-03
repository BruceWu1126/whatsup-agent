# whatsup-agent

[![CI](https://github.com/BruceWu1126/whatsup-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/BruceWu1126/whatsup-agent/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/BruceWu1126/whatsup-agent)](https://github.com/BruceWu1126/whatsup-agent/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Ask a local LLM why your machine is slow, and get an answer grounded in real
measurements. `whatsup` gives an [Ollama](https://ollama.com) model one tool,
`system_probe(aspect)`, that reads memory, CPU load, disk usage and the
biggest processes through [psutil](https://github.com/giampaolo/psutil). The
model calls the tool, reads the numbers, and answers by quoting them.

It is for anyone who wants a quick, explained diagnosis of a Linux machine
(WSL included) without sending anything to a cloud service: the model runs
on your machine, and every number it quotes comes from a measurement.

<!-- example-run:start -->
Shape of a run (tool calls are logged on stderr, the answer goes to stdout; numbers depend on your machine):

```text
$ whatsup "why is my machine slow right now?"
INFO     whatsup.agent: [step 1] system_probe(aspect='memory') -> {"aspect": "memory", "total_gib": ..., "used_percent": ..., ...}
INFO     whatsup.agent: [step 1] system_probe(aspect='cpu') -> {"aspect": "cpu", "logical_cpus": ..., "load_1m": ..., ...}
INFO     whatsup.agent: answer after 2 model call(s) and 2 tool call(s) in ... s
<one to four sentences that quote those numbers and name the bottleneck>
```
<!-- example-run:end -->

## Install

| You need | Why | How |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | installs whatsup and the Python it needs | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| [Ollama](https://ollama.com/download) | runs the model locally | see link, then `ollama serve` |
| a model with tool support | answers the question | `ollama pull qwen3.5:4b` (the default) |

Install the `whatsup` command from the latest release:

```bash
uv tool install git+https://github.com/BruceWu1126/whatsup-agent@v0.2.0
whatsup --version
```

## Usage

```bash
whatsup                                   # asks "Why is my machine slow right now?"
whatsup "is my disk the problem?"         # your own question
whatsup --probe memory                    # one measurement as JSON, no model needed
whatsup -v --log-file whatsup.log         # debug details on screen, full log in a file
```

| Option | Effect |
|---|---|
| `-m`, `--model NAME` | Ollama model (default `qwen3.5:4b`, or `$WHATSUP_MODEL`) |
| `--max-steps N` | stop after N model calls (default 6) |
| `--think on\|off` | force the model's thinking mode |
| `--probe ASPECT` | print one measurement: `memory`, `cpu`, `disk`, `processes` |
| `-q`, `--quiet` / `-v`, `--verbose` | log only warnings and errors / also debug details |
| `--log-file PATH` | append every log record, with timestamps, to PATH |

`OLLAMA_HOST` sets the server address (default `http://localhost:11434`);
`WHATSUP_DISK_PATH` the file system to measure (default `/`). Exit codes: `0`
success, `1` error, `2` Ollama unreachable or bad options.

## Documentation

- [Tutorial](docs/tutorials/tutorial.md): your first diagnosis, step by step.
- [API reference](https://brucewu1126.github.io/whatsup-agent/): generated from the docstrings.
- [How to build, version, package and release](docs/how-to/build-and-release.md).
- [Changelog](CHANGELOG.md).

## Development

```bash
git clone https://github.com/BruceWu1126/whatsup-agent.git && cd whatsup-agent
uv sync                          # Python 3.12 + every dependency, exact versions from uv.lock
uv run pre-commit install        # run the static analysis before each commit
uv run pytest                    # 40+ unit tests and the docstring examples, no Ollama needed
```

| Task | Command |
|---|---|
| lint (and fix what is safe) | `uv run ruff check --fix .` |
| format | `uv run ruff format .` |
| type-check | `uv run mypy` |
| every pre-commit hook on every file | `uv run pre-commit run --all-files` |
| tests with branch coverage | `uv run pytest --cov` |
| API reference in `site/` | `uv run pdoc -d google --no-include-undocumented -o site whatsup` |
| wheel and sdist in `dist/` | `uv build` |

### Static analysis

[Ruff](https://docs.astral.sh/ruff/) lints and formats; [mypy](https://mypy.readthedocs.io/)
checks the types in strict mode. Both are dev dependencies, so `uv sync`
installs them, and both are configured in [`pyproject.toml`](pyproject.toml)
(`[tool.ruff]`, `[tool.ruff.lint]`, `[tool.mypy]`): PEP 8, likely bugs,
import order, modern syntax, logging calls, and Google-style docstrings on
every public object. CI runs them on every push.

### Pre-commit hooks

[`.pre-commit-config.yaml`](.pre-commit-config.yaml) runs, before git creates
a commit: file hygiene, private-key detection, `ruff check --fix`,
`ruff format`, `mypy`, an SPDX licence-header check and `uv lock --check`.
Set it up once per clone with `uv run pre-commit install`; a failing hook
stops the commit. Hooks stay fast: the tests run in CI.

## Contributing

Bug reports and ideas are welcome in the [issues](https://github.com/BruceWu1126/whatsup-agent/issues).
To change the code, read [CONTRIBUTING.md](CONTRIBUTING.md): fork, branch,
keep the hooks and the tests green, and open a pull request.

## License

[MIT](LICENSE) © 2026 Bingda WU. Every source file carries an
`SPDX-License-Identifier: MIT` header.

## Contact

Bingda WU ([@BruceWu1126](https://github.com/BruceWu1126)), student at Mines
Saint-Étienne. Questions: open an [issue](https://github.com/BruceWu1126/whatsup-agent/issues).
