# Local development and repository layout

Run commands from the repository root. Use Python 3.13 and Node.js 22.12 or later.

```sh
npm --prefix app run setup
npm --prefix app run serve
```

Open [VEGA](http://127.0.0.1:8000/) or the [Invoice Assistant](http://127.0.0.1:8000/invoices). The dashboard uses the saved World Bank snapshot. The invoice workspace requires its Azure settings for storage and processing. See the [deployment guide](DEPLOYMENT.md).

## Where to find the code

| Path | What lives there |
| --- | --- |
| `app/backend/` | FastAPI, database migrations, ingestion, local tooling, tests, and optional legacy model code |
| `app/frontend/` | React UI, world map, and the exported VEGA risk snapshot in `public/vega/risk.json` |
| `app/vega/` | World Bank notebooks, prepared tables, and forecast experiments |
| `app/package.json`, `app/local.mjs`, `app/paths.py` | Local commands and shared paths |
| `app/requirements*.txt`, `app/requirements.lock`, `app/alembic.ini` | Python dependencies and database migration configuration |

Follow a country selection from `app/frontend/src/pages/Simulator.tsx` through the map, debt panel, and chat components. The panel reads the snapshot. The chat uses `app/backend/app/api/vega_chat.py` for country figures and report evidence. The [VEGA notebook guide](../app/vega/README.md) explains how to rebuild the snapshot.

`run_app.py` launches the combined app locally. `startup.sh` starts the same backend in Azure. The Python server serves the React build and API from one URL. Build and packaging details live in the [deployment guide](DEPLOYMENT.md).

## Local commands

| Command | Purpose |
| --- | --- |
| `npm --prefix app run build` | Build the React frontend |
| `npm --prefix app run check` | Run frontend, backend, local command, and legacy ML checks |
| `npm --prefix app run package` | Build the release ZIP at `app/backend/dist/app-service.zip` |
| `npm --prefix app run prepare` and `npm --prefix app run train` | Prepare inputs and train the optional legacy research simulator |
| `npm --prefix app start` | Start the prepared legacy simulator with the combined frontend |
| `npm --prefix app run dev` | Run Vite on port 5173 with the prepared local model API |

## Existing local files

After pulling the layout change, stop running apps and notebook kernels and deactivate any old root Python environment. Run `npm --prefix app run clean` to move older local data into `app/backend/data/` and saved model artifacts into `app/backend/ml/artifacts/`. It keeps old manifests, exports, and environments under ignored `app/backend/.local-archive/` and reports conflicting files before overwriting anything. The reviewed prediction JSON is at `app/backend/deploy/frontend_predictions.json`.

Cleanup also brings cached VEGA data and outputs into `app/vega/`. Re-register a VEGA Jupyter kernel from the new directory if an existing kernel uses the old path. The [notebook guide](../app/vega/README.md) has the commands.
