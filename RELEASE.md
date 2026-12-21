# Release process

Releases follow [Semantic Versioning](https://semver.org): `MAJOR` for breaking API, schema or
config changes, `MINOR` for new features, `PATCH` for bug fixes only. Each release has a
one-word codename: v1.0.0 was **Syrup**, v2.0.0 was **Tablet** and v3.0.0 is **Antibiotic**.

## Steps

1. Branch `release/vX.Y.Z` from `develop`.
2. Bump the version in `pyproject.toml`, `src/dengue_ews/__init__.py`,
   `frontend/package.json` and `tests/test_smoke.py`.
3. Re-run the studies if the model changed and refresh `docs/results.json`
   (see [development guide](docs/development/development.md#rebuilding-data-and-results)).
4. Move the `[Unreleased]` entries in [CHANGELOG.md](CHANGELOG.md) to a new version section.
5. Write `docs/releases/vX.Y.Z.md` from the previous release note.
6. Open a pull request into `main`; merge when CI passes.
7. Tag the merge commit and push the tag:

   ```bash
   git tag -a vX.Y.Z -m "vX.Y.Z — Codename Title"
   git push origin vX.Y.Z
   ```

8. Create the GitHub release from the tag and paste the release note.
9. Merge `main` back into `develop`.

Render and Vercel deploy `main` automatically.

## Hotfixes

Branch `hotfix/<name>` from `main`, bump the patch version, and follow steps 4–9.
