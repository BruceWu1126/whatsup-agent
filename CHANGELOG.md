# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/).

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
