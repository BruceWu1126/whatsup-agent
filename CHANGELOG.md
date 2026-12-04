# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/).

## [0.2.0] - 2026-12-04

### Added
- Logging at every level in every module; `-v/--verbose`, `--log-file`;
  `-q` now keeps warnings and errors. Exit code 2 when Ollama is unreachable.
- `ProbeError`: a failed measurement is reported to the model instead of
  crashing the run.
- Static analysis (Ruff, strict mypy) and pre-commit hooks, also run in CI.
- Unit tests for the logging, the CLI and the measurements (psutil mocked),
  docstring examples run as tests, branch coverage in CI.
- Google-style docstrings and an API reference generated with pdoc.
- SPDX licence headers, CONTRIBUTING.md, a tutorial and a build/release how-to.

### Fixed
- `system_probe` accepts aspect names in any case and with surrounding
  spaces (`" CPU"`): a model that ignored the schema got an error instead
  of the measurement.

### Changed
- The tool-call trace is now INFO log records on stderr instead of prints.
- The README is shorter: build and release details moved to
  `docs/how-to/build-and-release.md`.

## [0.1.1] - 2026-11-13

### Fixed
- Project URLs in the package metadata and README now point to the GitHub repository.

### Changed
- README shows a real run instead of a placeholder.

## [0.1.0] - 2026-11-13

### Added
- `system_probe(aspect)` tool: memory, cpu, disk and processes, measured with psutil.
- Tool-calling loop around the Ollama chat API, bounded by `--max-steps`.
- `whatsup` command line: question argument, `--model`, `--think`, `--quiet`, `--probe`, `--version`.
- uv build configuration: dependency ranges, `uv.lock`, `uv_build` backend, wheel and sdist.
- Unit tests that need no Ollama server.
