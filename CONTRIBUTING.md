# Contributing

Thanks for helping improve the Dengue Early Warning System. This guide covers the workflow;
[docs/development/development.md](docs/development/development.md) covers setup and commands.

## Ground rules

- **No look-ahead.** A forecast at origin `t` may only use data available at `t`.
- **From-scratch numerics.** `src/dengue_ews/numerics`, `model` and `forecast` must not use
  SciPy, scikit-learn, statsmodels or NumPy shortcuts such as `np.interp` or `np.trapz`.
  SciPy is welcome in tests and audits as an independent reference.
- **Honest results.** Never hard-code or tune numbers for the dashboard. If a change moves the
  back-test results, re-run the studies, update `docs/results.json` and the report docs, and
  say so in the pull request.
- **Real data only.** New data sources need a download script, a checksum in
  `data/raw/MANIFEST.json` and an entry in `docs/architecture/data-sources.md`.

## Workflow

1. Open an issue first for anything larger than a small fix.
2. Branch from `develop`: `feature/<name>`, `bugfix/<name>`, `docs/<name>`, `refactor/<name>`.
3. Commit with [Conventional Commits](https://www.conventionalcommits.org/):

   ```text
   feat(forecast): add 16-week horizon
   fix(api): return 422 for non-Monday origins
   docs(readme): clarify Render setup
   ```

4. Run the checks before pushing:

   ```bash
   ruff check src tests scripts && mypy src && pytest
   cd frontend && npm run lint && npm run typecheck && npm test
   ```

5. Open a pull request into `develop` using the template. CI must pass.
6. Add a line under `[Unreleased]` in [CHANGELOG.md](CHANGELOG.md).

## Code style

- Python: ruff (line length 100), strict mypy, type hints everywhere, docstrings on public
  functions.
- TypeScript: ESLint and `tsc --noEmit` clean; keep existing `data-testid` attributes, the
  end-to-end tests rely on them.
- Docs: sentence-case headings, fenced code blocks with a language, lines of about 100 characters.

By contributing you agree that your work is released under the [MIT License](LICENSE) and you
agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md).
