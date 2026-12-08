# Repository layout and local commands

The application source and build files live under `app/`.

```text
app/frontend/   React/Vite source, assets and tests
app/backend/    FastAPI, migrations, ingestion and tests
app/ml/         Training, inference, notebooks and local model artifacts
app/test_junk/  Archived code and local leftovers
docs/           Project and use-case documentation
.github/        Workflows and Copilot instructions
```

The npm manifests, Python requirements and Alembic configuration are under
`app/`. The root Python build metadata supports `pip install -e .`.
`startup.sh` stays at the repository root. The App Service packager puts the
requirements, startup script, migrations and application at their established
paths inside the ZIP.

## First setup in VS Code

Install Node 22.12+ (or 24 LTS), Python 3.13 and Git, then open the repository root.
The current checkout was also verified with its existing Python 3.14 environment.
Use PowerShell on Windows; these npm commands work on macOS/Linux too:

```powershell
npm --prefix app run setup
npm --prefix app run prepare
npm --prefix app run train
npm --prefix app start
```

1. **Setup** creates/reuses `app/backend/.venv`, installs Python/frontend dependencies
   and builds the frontend. It preserves an earlier root virtual environment in
   `app/test_junk/local-environments/` only after the new environment/build succeeds.
2. **Prepare** downloads the 1990–2025 numerical snapshot and default workbook,
   current citation PDFs and historical World Bank report corpus to `app/data/`.
   Network access is required. Downloads and training are separate steps.
3. **Train** evaluates/refits the structured model and separate numerical + TF-IDF
   model into `app/ml/artifacts/local-simulator/`, writes their manifests, then exits.
   Saved metrics retain the experimental/calibration limitations.
4. **Start** builds and serves both frontend/API at <http://127.0.0.1:8000>.
   It reuses the saved models. Ctrl+C stops the app.

An already prepared checkout only needs `npm --prefix app start`. The startup command never
silently trains or substitutes dummy predictions. Missing models explain which
preparation/training commands are required. Use `npm --prefix app start -- --port 8001` if needed.

## Development and verification

```powershell
npm --prefix app run dev
npm --prefix app run check
npm --prefix app run package
```

Development runs Vite on port 5173 and the configured model API on 8000, with reload.
Checks use isolated synthetic data for backend/ML tests; optional notebook-specific
tests need `app/ml/notebooks/requirements.txt`. Packaging produces
`app/dist/app-service.zip` and does not deploy. Azure activation remains manual.

Direct Python modules remain available through `app/backend/.venv`:
`app.scripts.*`, `backend.ingestion.cli`, and `ml.*`. Archived code is never added
to Python's path or TypeScript's source tree.

## Existing checkouts and saved models

`git pull` updates tracked code; it leaves local environments, caches, downloads,
database files and exports behind. For the Windows Explorer view with both old
and new folders, stop local apps and notebook kernels, then run in PowerShell:

```powershell
deactivate
git pull --ff-only
npm --prefix app run clean
npm --prefix app run setup
```

Use `deactivate` only when an old `.venv`/`.deployvenv` is active; the screenshot's
`(.deployvenv)` prompt indicates it is. Cleanup refuses to move the active old
environment. It can create `app/backend/.venv` and run its standard-library migration
before app dependencies are installed. Use that environment for future VS Code
Python selection. Archived environments are preservation copies, not portable
environments to reactivate.

`npm --prefix app run clean` handles `.deployvenv`, `.venv`, root caches, old source/checkpoint
leftovers, build directories and package metadata. Root prediction/report/Cosmos
export files are preserved in ignored `app/test_junk/local-artifacts/root-exports`;
they do not replace `app/deploy/frontend_predictions.json`. Root SQLite files move
to `app/data/databases`; legacy relative SQLite settings follow the new paths.
External database URLs/paths remain unchanged. Stop database users first; detected
WAL/journal sidecars block cleanup until checkpointed. The script does not delete
database sidecars. Cleanup preserves other root folders. Necessary root manifests and `.env` remain.

Setup migrates the old `data/` and `ml/artifacts/` directories to their matching paths under `app/`.
It converts saved run paths without changing model, snapshot, corpus or baseline
prediction bytes, and archives the original manifests. Two conflicting data roots
are merged only when paths are disjoint or the overlapping files have identical
bytes. Duplicate originals are archived; differing files stop all data moves for
reconciliation. Existing archive directories are preserved with numbered new
destinations on repeated cleanup.
Explicit external file paths stay external. Foreign machine paths are not inferred.
Existing relative `RAW_DATA_DIR=data/raw` and `REPORT_DATA_DIR=data/reports` settings
are recognized at runtime; `.env` is not rewritten.

The existing reviewed Windows JSON moved byte-for-byte to
`app/deploy/frontend_predictions.json`. Ordinary App Service packaging still ships
only that reviewed JSON, not the local models/corpus. The full Azure simulator
requires the packaging/storage/authentication work described in the
[Copilot runbook](../.github/COPILOT_LOCAL_SETUP.md).
