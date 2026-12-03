# How to build, version, package and release whatsup-agent

A how-to guide for maintainers: each section answers one task with the
commands that do it. Everything goes through [uv](https://docs.astral.sh/uv/)
and two files: `pyproject.toml` (what we want) and `uv.lock` (what we got).
Both are committed.

## 1. Dependency management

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

## 2. Compilation

Python is not compiled to machine code, so "compilation" here means two
things:

- **byte-compilation** of the sources to `.pyc`: `uv sync --locked --compile-bytecode`
  (the same flag works for `uv pip install`). A syntax error fails this step.
- **building** the sources into distributable artefacts with the `uv_build`
  backend declared in `[build-system]` (see *Packaging*). The backend version
  is pinned there, so every machine builds the same way.

## 3. Version management

The version is written **once**, in `pyproject.toml`. The program reads it
back from the installed metadata (`whatsup --version`), so the two can never
disagree.

```bash
uv version                          # print the current version, e.g. whatsup-agent 0.2.0
uv version --bump patch --dry-run   # show what it would become (0.2.0 -> 0.2.1)
uv version --bump minor             # rewrite pyproject.toml and uv.lock (0.2.0 -> 0.3.0)
```

A release bumps the version, updates `CHANGELOG.md`, and is tagged and
published on GitHub: see [section 6](#6-release).

The project follows [Semantic Versioning](https://semver.org): patch for
fixes, minor for new backwards-compatible features, major for breaking
changes to the command-line interface.

## 4. Packaging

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
uv tool install dist/whatsup_agent-*-py3-none-any.whl
whatsup --version
```

## 5. Supply chain: audit and SBOM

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

## 6. Release

A release is a signed git tag plus a GitHub release page with notes and the
built files, so users download a fixed version instead of whatever is on
`main` today.

1. Check that `main` is green: `uv run pre-commit run --all-files && uv run pytest`.
2. Bump the version and move the *Unreleased* entries of `CHANGELOG.md` under
   the new version: `uv version --bump minor`.
3. Commit, tag and push:

   ```bash
   git commit -am "Release 0.2.0"
   git tag -s v0.2.0 -m "whatsup-agent 0.2.0"
   git push --follow-tags
   ```

4. Build the files to attach: `uv build` (wheel and sdist in `dist/`).
5. On GitHub: **Releases > Draft a new release**, choose the tag, title
   `whatsup-agent 0.2.0`, paste the CHANGELOG section as notes, attach the two
   files of `dist/`, and **Publish release**.

The API reference is not part of the release: `.github/workflows/docs.yml`
deploys it to GitHub Pages on every push to `main`.
