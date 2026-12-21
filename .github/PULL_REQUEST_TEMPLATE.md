## Summary

<!-- What does this change do and why? Use a Conventional Commit title, e.g. `fix(forecast): ...`. -->

## Changes

-

## Screenshots

<!-- For UI changes: before and after. Delete if not relevant. -->

## Testing

- [ ] `ruff check src tests scripts` and `mypy src`
- [ ] `pytest` (with `TEST_DATABASE_URL` set)
- [ ] `npm run lint && npm run typecheck && npm test` in `frontend/`
- [ ] Numbers in `docs/results.json` re-exported if model results changed

## Checklist

- [ ] No look-ahead: forecasts only use data up to the origin week
- [ ] Docs and `CHANGELOG.md` updated
- [ ] No secrets, credentials or raw data files committed

## Breaking changes

<!-- API, database schema or config changes that need action. "None" if none. -->

## Related issues

<!-- Closes #... -->
