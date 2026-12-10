# SovereignRisk AI

A local research app for country indicators and baseline-versus-shock simulation,
with a separate numerical + report-text prediction model and cited country reports.
The probabilities remain experimental; hosting the app does not establish
production calibration or causal policy effects.

## Run locally from VS Code

Open this repository folder. Install Git, Node.js 22.12+ or 24 LTS, and Python 3.13.
Run these commands from the repository root (PowerShell on Windows):

```powershell
npm --prefix app run setup
npm --prefix app run prepare
npm --prefix app run train
npm --prefix app start
```

Open <http://127.0.0.1:8000/simulator?country=IND>. Keep the terminal open; Ctrl+C
stops it. On subsequent runs, use **`npm --prefix app start`**. Existing prepared models are
reused; datasets are not downloaded and models are not retrained at startup.

If an existing Windows checkout still shows old folders after pulling, stop local
apps/notebook kernels, run `deactivate` if an old Python environment is active, then
run **`npm --prefix app run clean`** from the root. Git does not move ignored/untracked local
files. Cleanup preserves old environments, caches and loose exports in `app/test_junk`,
moves a root SQLite database under `app/data/databases`, and combines nonconflicting
old/new data folders. It does not download, train or replace reviewed predictions.
Then use `npm --prefix app run setup` to install the new environment's dependencies.

- `setup`: install Python into `app/backend/.venv`, install frontend dependencies/build.
- `clean`: migrate local leftovers after a pull without downloading or training.
- `prepare`: obtain numerical inputs, default labels, citation PDFs and report corpus.
- `train`: evaluate/refit both models locally, save artifacts, then exit.
- `start`: build and serve the frontend/API together.
- `dev`: run Vite on port 5173 and the model API on 8000 with source reload.
- `check`: run orchestration, frontend, backend and ML checks.
- `package`: create the manual App Service release ZIP; no deployment.

Use `npm --prefix app start -- --port 8001` to select another port. See `npm --prefix app run help` for the
command list. Downloads/installations need internet; prepared model scoring does
not require Azure, SQL, Docker or a hosted language model.

## Layout

| Folder | Purpose |
| --- | --- |
| `app/frontend` | Minimal React UI: map, simulator, indicators and summary |
| `app/backend` | FastAPI, ingestion, database migrations and backend tests |
| `.github` | Copilot runbook, CI and manually triggered deployment workflows |
| `docs` | Use cases, model limitations, local setup and Azure plans |
| `app` | npm orchestration, Python scripts, local data and release tooling |
| `app/ml` | Model training/inference, tested notebooks and ignored model artifacts |
| `app/test_junk` | Preserved inactive code, placeholders and older local leftovers |

The npm manifests, Python requirements, and Alembic config live in `app/`.
Run source migrations from the repository root with `python -m alembic -c app/alembic.ini upgrade head`.
The Azure release ZIP places its requirements, migrations, and startup script at their existing deployment paths.
Downloaded data lives in `app/data`; trained models live in `app/ml/artifacts`.
Neither is committed. The existing reviewed Windows prediction JSON is preserved
at `app/deploy/frontend_predictions.json`.

## Documentation

VEGA and the Azure-backed Invoice Assistant share the same FastAPI server and
App Service release: VEGA at `/`, invoices at `/invoices`, and the invoice API at
`/api/invoices`. Use `npm --prefix app run serve` for combined local testing without
training. The release ZIP also includes `run_app.py` for Windows/macOS/Linux local
testing with existing Azure services. Azure uses `bash startup.sh`.
The standalone `npm --prefix app run invoices` launcher remains available for
local invoice work. Configure invoice services and App Service authentication
before using hosted invoices; see [shared hosting setup](app/infrastructure/azure/README.md).

- [Repository layout, migration and commands](docs/REPOSITORY_LAYOUT.md)
- [Copilot: local setup, then implement Blob/Cosmos migration](.github/COPILOT_LOCAL_SETUP.md)
- [Blob/Cosmos migration implementation phases](.github/COPILOT_BLOB_COSMOS_MIGRATION.md)
- [Local simulator, data and model details](docs/use-cases/use-case-1-local-demo.md)
- [Model card](docs/MODEL_CARD.md) and [current project state](docs/PROJECT_STATE.md)
- [Azure inventory](.github/AZURE_SERVICES.md) and [handoff](docs/AZURE_HANDOFF.md)
- [Archived-file inventory](app/test_junk/README.md)

The selected durable-storage target is Blob/ADLS + Cosmos DB, without PostgreSQL.
The Windows Copilot runbook now instructs the code migration; it is not implemented
by this documentation update. Azure access uses keys/connection strings and private
endpoints. The existing identity-based Blob prediction adapter still needs key-auth
support; the runbook reports that and the remaining packaging/storage/network gaps.
The current ordinary release excludes local model artifacts/runtime. Cloud changes,
uploads and deployment remain separate actions.
