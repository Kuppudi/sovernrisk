# Copilot runbook: local setup, then Blob/Cosmos migration

For the Invoice Assistant only, use the [local Azure invoice setup](../docs/invoice-assistant/architecture.md#run-the-invoice-assistant-locally).
It uses its own local start command and does not require this simulator or storage migration runbook.

Execute this runbook in **Copilot Agent inside Windows VS Code**, using a session
on the computer where the app will run. Perform the work, not just a proposed plan.
The objective is a verified local baseline, implementation of the Blob/Cosmos-only
storage migration, and an honest Azure verification/cutover report. The user
selected no PostgreSQL runtime. The migration code has not been implemented here
merely by updating this runbook.

## Start here

1. Open the repository folder containing `package.json`, `pyproject.toml`,
   `frontend/`, `backend/`, `app/` and `ml/`.
2. Open Copilot Chat in Agent mode and attach this file.
3. Send: **Execute .github/COPILOT_LOCAL_SETUP.md in order. Set up and verify both
   local models/the simulator, then implement the PostgreSQL-to-Blob/Cosmos migration
   by executing .github/COPILOT_BLOB_COSMOS_MIGRATION.md. Keep deployment manual.**

Read `.github/copilot-instructions.md`, `docs/PROJECT.md`, `docs/PROJECT.md#architecture-decision-history`,
`docs/MODEL_CARD.md`, `docs/DEVELOPMENT.md`, the local demo guide,
`.github/AZURE_SERVICES.md` and `docs/AZURE_HANDOFF.md` first. Recent local-demo and
key-access decisions supersede older unavailable-model/identity-based plans.

Preserve user edits, `.env`, prior artifacts and
`app/backend/deploy/frontend_predictions.json`. Keep data/models/reports ignored. Do not
import archived code from `test_junk`. Repository code/test changes are authorized.
Do not provision/deploy Azure, assign roles, change networking or start cloud
compute. Discovery is read-only; live writes/publishing require the exact app-owned
scope and plan described in the migration runbook. Azure data access uses existing
**keys/connection strings and private endpoints**; never ask for keys in chat,
print them or commit them. Existing deployment authentication stays.

Use real inputs and check command exit codes/output files. Resolve routine setup
problems and give short progress updates. Record outcomes under ignored
`app/backend/data/scenario-verification/copilot-local-azure-report.md`. If a source fix is
needed, follow the repository's feature-branch rules. Do not silently substitute
dummy results or omit the second model to declare completion.

## 1. Verify checkout and tools

Use VS Code's root **PowerShell** terminal:

```powershell
git status --short --branch
git remote -v
node --version
npm --version
py -3.13 --version
```

Use Git, Node 22.12+ or 24 LTS, and Python 3.13. The runner can reuse a compatible
existing Python 3.12+ interpreter (`VEGA_PYTHON` selects one explicitly). Check before
asking for installations. Identify the remote for `Kuppudi/sovernrisk`, not the
older sibling repository. Fast-forward the appropriate checkout if safe; do not
switch/discard user work or force a pull. Record the commit used.

## 2. Set up Python/frontend with one command

An old Windows checkout can still show `.deployvenv`, `.venv`, `data`, `scripts`,
`ingestion`, caches and exports after pulling: Git does not move ignored/untracked
local files. Stop local apps/notebook kernels and run `deactivate` in the terminal
if a root virtual environment is active. Then `npm --prefix app run clean` performs just the
local migration; it needs no installed app dependencies, downloads or training.
Preserve exported predictions; cleanup archives them separately from the reviewed
deployment JSON. Never manually delete a data folder or an SQLite WAL/journal to
make cleanup pass.

```powershell
npm --prefix app run setup
```

This creates/reuses `app/backend/.venv`, installs locked backend + scenario dependencies,
installs/builds the frontend and migrates older local paths. The old root virtual
environment is archived only after successful setup. Root `data/` moves to
`app/backend/data/`; original run manifests are backed up before path conversion. Model,
corpus and numerical snapshot bytes/hashes are preserved. Disjoint data merges and
identical overlaps are supported; differing files stop with an explanation. Old
`.venv` and `.deployvenv` are archived only when inactive. Do not delete inputs to
resolve a conflict blindly. A root SQLite database moves under `app/backend/data/databases`
with legacy relative URL compatibility; external database paths are unchanged.

Check the new environment, successful dependency check, and
`app/frontend/dist/index.html`. No Docker, SQL or Azure service is required.

## 3. Prepare real inputs and report collections

```powershell
npm --prefix app run prepare
```

This runs the three preparation modules under `app.backend.scripts` sequentially:

1. World Bank numerical indicators and BoC-BoE default-history labels (1990-2025).
2. Reviewed India/Kenya/Pakistan citation PDFs, extracted with physical page numbers.
3. Historical World Bank country-report corpus with publication/disclosure metadata.

Verify:

| Location | Purpose |
| --- | --- |
| `app/backend/data/raw/local-simulator/wdi-snapshot.json` | Nine numerical model inputs |
| `app/backend/data/raw/local-simulator/BoC-BoE-Database-2026.xlsx` | Supervised default-outcome labels |
| `app/backend/data/raw/local-simulator/inputs.json` | Version, scope and integrity metadata |
| `app/backend/data/scenario-evidence/index.json` | Country-scoped citation passages/PDF references |
| `app/backend/data/scenario-corpus/reports.json` | Dated historical report text for the second model |

A **corpus** is a collection of documents used as a dataset. Historical report text
trains the second model; the few recent citation PDFs serve the summary and cannot
train it alone. Downloads can take time; let them complete and reuse checkpoints.
Record actual report/country/year coverage, not a promised fixed document count.
If a matching prepared run already exists, verify its input paths/hashes and reuse
it instead of redownloading. A short dashboard snapshot cannot replace long history.

## 4. Train both models, then exit

```powershell
npm --prefix app run train
```

The structured pipeline evaluates its event-rate/logistic/gradient-boosting
candidates, selects on validation data and separately refits for latest-data
research estimates. The second supervised logistic model combines the numerical
inputs with TF-IDF report text and has a matched numerical-only comparator.
Train on the local CPU; no language-model download or Azure ML job is involved.
Retain chronological splits, report availability dates and preprocessing boundaries.
Do not tune on the test period or invent a higher stressed score.

Verify under `app/backend/ml/artifacts/local-simulator/`:
`latest_research_model.joblib`, matching `frontend_predictions.json`,
`text_enhanced_model.joblib`, `metrics.json`, `text_metrics.json`,
`local-run.json` and `text-run.json`. Report model/dependency versions, dataset/corpus
hashes, dates, split row/default-event counts and measured evaluation results.
Prior text results did not improve Brier score; do not assert improved accuracy
unless this run demonstrates it. Refit artifacts are not independently validated
by earlier test metrics. The command must finish without starting a server.

Explicit alternative inputs/output are supported through the underlying launcher,
for example `npm --prefix app run train -- --snapshot PATH --default-workbook PATH --output PATH`.
Never load untrusted artifacts or replace the reviewed deployment JSON.

## 5. Start the locally hosted app

```powershell
npm --prefix app start
```

Open <http://127.0.0.1:8000/simulator?country=IND>. Keep its dedicated terminal open.
Startup builds the frontend and reuses saved models; it does not download data or
train. If port 8000 is occupied, use `npm --prefix app start -- --port 8001` and adjust checks.
Do not kill unrelated processes. For live source reload use `npm --prefix app run dev` instead;
that runs Vite on 5173 and the model API on 8000.

## 6. Run the automated checks

In another root terminal:

```powershell
npm --prefix app run check
```

This checks the command runner, frontend tests/build, and backend/ML tests using
isolated synthetic fixtures. Optional notebook checks need
`app/backend/ml/notebooks/requirements.txt`. Report skipped checks, failures and runtime used.
Do not install a database merely to satisfy the legacy SQL-backed `/health` route;
`/api/scenarios/status` is this local simulator's readiness endpoint.

## 7. Verify actual data and browser behavior

```powershell
$SimulatorBaseUrl = "http://127.0.0.1:8000"
Invoke-RestMethod "$SimulatorBaseUrl/api/scenarios/status"
Invoke-RestMethod "$SimulatorBaseUrl/api/scenarios/presets"
$ScenarioBody = @{ country_iso3 = "IND"; presets = @("growth_slowdown") } | ConvertTo-Json
Invoke-RestMethod "$SimulatorBaseUrl/api/scenarios" -Method Post -ContentType "application/json" -Body $ScenarioBody
```

Require `ready: true`. Run each preset and all three combined for IND/KEN/PAK:
12 real-data calls. Verify baseline reproduction, finite probabilities/deltas,
actual input/source years, `text_enhanced.status`, summary, country citations and
saved run ID. Verify `/api/scenarios/runs/{run_id}/export` matches the saved record.
Save an example under ignored `app/backend/data/scenario-verification/`.

In the browser check map/country selection, indicators, shock controls, both
estimates, citations, country changes clearing prior results, and JSON download.
If browser tools are unavailable, report exactly which manual checks remain.
Missing text/evidence is a partial result, not complete setup. Diagnose it and
continue independent migration code/tests without fabricating outputs.

## 8. Record the restart command

Future sessions only need `npm --prefix app start` (or `npm --prefix app run dev` for development). Record any
nondefault `--port`/`--output` arguments. Leave the working server running for the
user; Ctrl+C stops it. Do not retrain on every start. Preserve input/model paths
and restart after artifact changes. Then implement the migration below.

## 9. Implement Blob/Cosmos storage and remove the PostgreSQL runtime

**Read and execute every phase of
[COPILOT_BLOB_COSMOS_MIGRATION.md](COPILOT_BLOB_COSMOS_MIGRATION.md).** This is now
an implementation stage, replacing the earlier assessment-only stage. Do not stop
with a settings list or tell the user to continue using PostgreSQL.

| Destination | Target responsibility |
| --- | --- |
| `sovernriskai` ADLS | Versioned numerical inputs, labels and training snapshots |
| `sovernriskaiv1` Blob | Models, prediction bundles, PDFs/corpus files and complete audit JSON |
| `wbgpoc-cosmosdb` Cosmos | Catalog/queryable metadata, report chunks, prediction/version references, run/refresh indexes |
| Existing App Service | Frontend + FastAPI with the implemented storage clients and model runtime |

Verify actual API, database/container names, partition keys and ownership. Do not
create the earlier proposed `vega`/container names automatically. Use keys and
private endpoints, not role-assignment or managed-identity prerequisites. Keep
existing PostgreSQL resources/data intact; the migration removes application
usage and does not automatically copy old SQL records.

The linked runbook covers API/health/report/ingestion rewiring, model hydration,
source precedence, dependencies, packaging, no-SQL tests, CI and private networking.
Use injected SDK/repository fakes to complete code when credentials/network access
are missing. Do not substitute SQLite or silently fall back to SQL/local state in
Azure mode. Preserve the explicit frozen-file demo and offline model training.

## 10. Verify the implemented code and Azure reads

After implementing the linked runbook, run the updated root checks and package
smoke tests without SQL services/libraries. Implement `npm --prefix app run storage:check` as a
read-only configuration/DNS/SDK-read diagnostic and document its actual settings.
Run it only after adding that command. Keep cloud write/publish tests within the
operator-confirmed app-owned scope described in the migration runbook.

Repeat the baseline comparison with matching trusted artifacts: all 12 country/
shock cases, both models, country/page citations, durable history and exact saved
JSON export. Separate offline fake checks, real Azure reads, real writes and hosted
checks. Missing keys/private connectivity or owner-created namespaces block live
verification, not repository code/test work. Never label an untested stage complete.

## 11. Deliver the migration and exact settings/cutover handoff

Save `app/backend/data/scenario-verification/copilot-local-azure-report.md` and summarize:

1. What code was replaced, remaining SQL gaps (if any), tests/build/package results.
2. Verified existing resources/namespaces/partitions and access/network evidence.
3. Caller → destination → **implemented** setting-name mapping. Distinguish access
   keys from model paths/hashes. Keep actual secrets out of the report/chat.
4. Exact npm commands, model versions/hashes, local URL and baseline comparisons.
5. Live operations actually verified versus blocked, and any owner-created scope
   or private connectivity needed. No automatic PostgreSQL resource deletion.
6. Reviewable publish/cutover/rollback steps and later **manual** deployment.

Follow the feature-branch workflow. Do not merge or deploy unless separately
requested. Removing `DATABASE_URL` from App Service is a later manual cleanup after
the no-SQL application path is verified; changing that setting alone is not this
migration. Existing model quality/calibration limitations remain unchanged.

## References

- [Blob/Cosmos implementation phases](COPILOT_BLOB_COSMOS_MIGRATION.md)
- [Existing resource inventory](AZURE_SERVICES.md)
- [Local layout and commands](../docs/DEVELOPMENT.md)
- [Simulator/model details](../docs/use-cases/use-case-1-local-demo.md)
