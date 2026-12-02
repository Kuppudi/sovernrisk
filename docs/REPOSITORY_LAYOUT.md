# Repository layout and local commands

The visible top-level directories are:

```text
frontend/    React/Vite source, assets and frontend tests
backend/     FastAPI, database migrations, ingestion, backend tests and .venv
.github/     CI/manual release workflows and Copilot instructions
docs/        Current product, use-case, model and Azure documentation
app/         Local orchestration, preparation scripts, data and release tooling
ml/          Training/inference modules, tested notebooks and ignored model artifacts
test_junk/   Preserved inactive pages, placeholders, old tools and local leftovers
```

Git's `.git/` metadata stays in place. Necessary root files remain: `package.json`
and its lockfile provide the npm commands; `pyproject.toml`, `setup.cfg` and
`requirements*` install Python dependencies; `alembic.ini` and `startup.sh` support
existing database migrations/manual App Service releases. `.env` remains ignored.
`setup.cfg` puts generated Python package metadata under `backend/.build`.

## First setup in VS Code

Install Node 22.12+ (or 24 LTS), Python 3.13 and Git, then open the repository root.
The current checkout was also verified with its existing Python 3.14 environment.
Use PowerShell on Windows; these npm commands work on macOS/Linux too:

```powershell
npm run setup
npm run prepare
npm run train
npm start
```

1. **Setup** creates/reuses `backend/.venv`, installs Python/frontend dependencies
   and builds the frontend. It preserves an earlier root virtual environment in
   `test_junk/local-environments/` only after the new environment/build succeeds.
2. **Prepare** downloads the 1990–2025 numerical snapshot and default workbook,
   current citation PDFs and historical World Bank report corpus to `app/data/`.
   Network access is required. Downloads and training are separate steps.
3. **Train** evaluates/refits the structured model and separate numerical + TF-IDF
   model into `ml/artifacts/local-simulator/`, writes their manifests, then exits.
   Saved metrics retain the experimental/calibration limitations.
4. **Start** builds and serves both frontend/API at <http://127.0.0.1:8000>.
   It reuses the saved models. Ctrl+C stops the app.

An already prepared checkout only needs `npm start`. The startup command never
silently trains or substitutes dummy predictions. Missing models explain which
preparation/training commands are required. Use `npm start -- --port 8001` if needed.

## Development and verification

```powershell
npm run dev
npm run check
npm run package
```

Development runs Vite on port 5173 and the configured model API on 8000, with reload.
Checks use isolated synthetic data for backend/ML tests; optional notebook-specific
tests need `ml/notebooks/requirements.txt`. Packaging produces
`app/dist/app-service.zip` and does not deploy. Azure activation remains manual.

Direct Python modules remain available through `backend/.venv`:
`app.scripts.*`, `backend.ingestion.cli`, and `ml.*`. Archived code is never added
to Python's path or TypeScript's source tree.

## Existing checkouts and saved models

`git pull` updates tracked code; it leaves local environments, caches, downloads,
database files and exports behind. For the Windows Explorer view with both old
and new folders, stop local apps and notebook kernels, then run in PowerShell:

```powershell
deactivate
git pull --ff-only
npm run clean
npm run setup
```

Use `deactivate` only when an old `.venv`/`.deployvenv` is active; the screenshot's
`(.deployvenv)` prompt indicates it is. Cleanup refuses to move the active old
environment. It can create `backend/.venv` and run its standard-library migration
before app dependencies are installed. Use that environment for future VS Code
Python selection. Archived environments are preservation copies, not portable
environments to reactivate.

`npm run clean` handles `.deployvenv`, `.venv`, root caches, old source/checkpoint
leftovers, build directories and package metadata. Root prediction/report/Cosmos
export files are preserved in ignored `test_junk/local-artifacts/root-exports`;
they do not replace `app/deploy/frontend_predictions.json`. Root SQLite files move
to `app/data/databases`; legacy relative SQLite settings follow the new paths.
External database URLs/paths remain unchanged. Stop database users first; detected
WAL/journal sidecars block cleanup until checkpointed. The script does not delete
database sidecars. Unknown root folders are reported for review rather than moved
blindly. Necessary root manifests and `.env` remain.

Setup recognizes the old root `data/` directory and migrates it to `app/data/`.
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
