# Release process

Releases follow [Semantic Versioning](https://semver.org): `MAJOR` for breaking API, schema,
configuration or page-address changes, `MINOR` for new features, `PATCH` for fixes only.

| Version | Name | Notes |
| --- | --- | --- |
| v4.0.0 | **Painkiller** | [Provincial Forecasts](docs/releases/v4.0.0.md) |
| v3.0.0 | **Antibiotic** | [Product Redesign](docs/releases/v3.0.0.md) |
| v2.0.0 | **Tablet** | [Live Deployment](docs/releases/v2.0.0.md) |
| v1.0.0 | **Syrup** | [Foundation](docs/releases/v1.0.0.md) |

## 1. Prepare

1. Bump the version in `pyproject.toml`, `src/dengue_ews/__init__.py`, `frontend/package.json`,
   `frontend/package-lock.json` and `tests/test_smoke.py`.
2. Set `RELEASE_NAME` in `frontend/src/components/Layout.tsx`.
3. Regenerate what contains the version: the back-test cache (`python scripts/run_backtest.py`,
   then update its file name in `.gitignore`) and `docs/api/openapi.json`.
4. If the model or data changed, re-run the studies and refresh `docs/results.json`; see the
   [development guide](docs/development/development.md#rebuilding-data-and-results).
5. Move the `[Unreleased]` entries in [CHANGELOG.md](CHANGELOG.md) to the new version.
6. Write `docs/releases/vX.Y.Z.md` with the same sections as the previous note, and update the
   README badges and *App versions* table, this file, [SECURITY.md](SECURITY.md) and
   [ROADMAP.md](ROADMAP.md).

## 2. Check

Run the commands in the README's [Testing](README.md#-testing) section and the
[post-deploy checklist](docs/deployment/deployment.md#4-post-deploy-checklist) afterwards.

## 3. Publish

```bash
git tag -a vX.Y.Z -m "vX.Y.Z — Name"
git push origin main vX.Y.Z
```

Pushing `main` makes Render and Vercel deploy, and starts the Deploy Production workflow. Then
create the GitHub release from the tag and paste the release note. Do not move a tag after it has
been pushed.

## Hotfixes

Branch `hotfix/<name>` from `main`, bump the patch version and follow the same steps.
