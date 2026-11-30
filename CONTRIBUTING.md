# Contributing

1. Fork and create a branch.
2. `pip install -e ".[dev]"`
3. Run `ruff check .`, `mypy src` and `pytest --cov=vaultcheck` before opening a pull request.
4. Add tests for any behaviour change and describe it in `CHANGELOG.md`.
