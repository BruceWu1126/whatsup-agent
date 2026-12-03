# Contributing to whatsup-agent

Thank you for helping. Small, focused changes are the easiest to review.

## Report a bug or ask for a feature

Open an [issue](https://github.com/BruceWu1126/whatsup-agent/issues) with:
what you ran, what you expected, what happened, and the output of
`whatsup -v --log-file whatsup.log ...` (attach `whatsup.log`).

## Change the code

1. Fork the repository and create a branch: `git switch -c fix-<issue>-<short-name>`.
2. Set up the environment and the git hooks:

   ```bash
   uv sync
   uv run pre-commit install
   ```

3. Make the change, with a test that fails without it (`tests/`). Public
   functions need a Google-style docstring (`Args:`, `Returns:`, `Raises:`);
   new files start with the two SPDX lines of the other files.
4. Check everything locally:

   ```bash
   uv run pre-commit run --all-files   # ruff, mypy, licence headers, uv.lock
   uv run pytest --cov                 # tests and docstring examples
   ```

5. Commit one logical change per commit, with a message that says what and
   why (`Fix: ...`, `Add ...`, `Document ...`), and sign your commits if you can.
6. Push and open a pull request that explains the change and how you tested
   it; write `Fixes #<issue>` if it closes an issue. CI must be green.

## Code conventions

- Formatting and linting: whatever `ruff format` and `ruff check` say
  (configured in `pyproject.toml`).
- Types: `mypy` in strict mode must pass on `src/`.
- Logging: `log = logging.getLogger(__name__)` in each module, lazy `%s`
  arguments, and only `whatsup.cli` configures handlers. Choose the level by
  who must act: DEBUG for developers, INFO for the normal trace, WARNING for
  a result the user should not trust, ERROR for a failed request, CRITICAL
  when nothing can work.

By contributing, you agree that your contribution is licensed under the
[MIT licence](LICENSE) of the project.
