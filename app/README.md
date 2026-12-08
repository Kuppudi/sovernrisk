# Local application tooling

Run npm commands from this directory. From the repository root, use `npm --prefix app`:

```powershell
npm run setup
npm run prepare
npm run train
npm start
```

For local leftovers after a Git pull, stop apps/notebook kernels, deactivate an
active root environment, then run `npm run clean`. It creates the new Python
environment if needed but installs no app dependencies and downloads/trains nothing.

Setup installs Python dependencies into `backend/.venv`, installs the frontend and
builds it. Preparation downloads the real numerical inputs, default-history labels,
reviewed citation PDFs and historical report corpus. Training fits both models and
exits. Startup builds and serves the prepared app at <http://127.0.0.1:8000> without
downloading datasets or retraining. Prepared checkouts only need `npm start`.

`npm run dev` runs Vite at <http://127.0.0.1:5173> and the API on port 8000 with
source reload. `npm run check` runs the local runner, frontend, backend and ML checks.
`npm run package` creates `app/dist/app-service.zip`; it does not deploy.

| Location | Purpose |
| --- | --- |
| `local.mjs` | Cross-platform npm command coordinator |
| `paths.py` | Shared local paths and old saved-path compatibility |
| `scripts/` | Preparation, migration, training/serve launcher and packaging modules |
| `data/` | Ignored numerical inputs, historical corpus, citation index, reports and scenario records |
| `deploy/frontend_predictions.json` | Existing reviewed Windows prediction JSON; preserved during setup/training |
| `infrastructure/azure/` | Existing Azure deployment guidance and optional ML job definition |
| `dist/` | Ignored generated release ZIPs |
| `tests/` | Command-runner checks |

Model binaries and evaluation outputs remain under `ml/artifacts/`. `local-run.json`
and `text-run.json` now prefer repository-relative paths. Setup converts this
checkout's old `data/` paths and preserves original manifests under
`test_junk/local-artifacts/`. It does not rewrite downloaded data or trusted hashes.
Nonconflicting old/new data directories merge safely; identical duplicate inputs
are preserved in the archive. Differing overlapping files stop with an explanation
instead of overwriting. Root SQLite files move into `app/data/databases` with legacy
relative URL support; root exports and both old environments are preserved separately.

The npm manifests, Python requirements and Alembic configuration live here.
The repository-level `pyproject.toml` and `setup.cfg` support editable installs.
The repository-level `startup.sh` is included at the root of the release ZIP. Do not import or serve anything
from `test_junk`; that directory is excluded from active builds and deployment.

See [the layout guide](../docs/REPOSITORY_LAYOUT.md) and
[the Copilot runbook](../.github/COPILOT_LOCAL_SETUP.md).
