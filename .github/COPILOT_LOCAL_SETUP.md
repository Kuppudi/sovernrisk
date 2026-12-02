# Copilot runbook: local simulator, both models, then Azure assessment

Execute this runbook in **Copilot Agent inside Windows VS Code**, using a session
on the computer where the app will run. Perform the work, not just a proposed plan.
The objective is a verified local simulator and a factual Azure gap report.

## Start here

1. Open the repository folder containing `package.json`, `pyproject.toml`,
   `frontend/`, `backend/`, `app/` and `ml/`.
2. Open Copilot Chat in Agent mode and attach this file.
3. Send: **Execute .github/COPILOT_LOCAL_SETUP.md in order. Set up and verify both
   local models/the simulator, then produce its required Azure assessment.**

Read `.github/copilot-instructions.md`, `docs/PROJECT_STATE.md`, `docs/DECISIONS.md`,
`docs/MODEL_CARD.md`, `docs/REPOSITORY_LAYOUT.md`, the local demo guide,
`.github/AZURE_SERVICES.md` and `docs/AZURE_HANDOFF.md` first. Recent local-demo and
key-access decisions supersede older unavailable-model/identity-based plans.

Preserve user edits, `.env`, prior artifacts and
`app/deploy/frontend_predictions.json`. Keep data/models/reports ignored. Do not
import archived code from `test_junk`. Do not provision/deploy Azure, assign roles,
change networking, upload cloud files or start cloud compute. Azure data access
uses existing **keys/connection strings and private endpoints**; never ask for
keys in chat, print them or commit them. Existing deployment authentication stays.

Use real inputs and check command exit codes/output files. Resolve routine setup
problems and give short progress updates. Record outcomes under ignored
`app/data/scenario-verification/copilot-local-azure-report.md`. If a source fix is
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
if a root virtual environment is active. Then `npm run clean` performs just the
local migration; it needs no installed app dependencies, downloads or training.
Preserve exported predictions; cleanup archives them separately from the reviewed
deployment JSON. Never manually delete a data folder or an SQLite WAL/journal to
make cleanup pass.

```powershell
npm run setup
```

This creates/reuses `backend/.venv`, installs locked backend + scenario dependencies,
installs/builds the frontend and migrates older local paths. The old root virtual
environment is archived only after successful setup. Root `data/` moves to
`app/data/`; original run manifests are backed up before path conversion. Model,
corpus and numerical snapshot bytes/hashes are preserved. Disjoint data merges and
identical overlaps are supported; differing files stop with an explanation. Old
`.venv` and `.deployvenv` are archived only when inactive. Do not delete inputs to
resolve a conflict blindly. A root SQLite database moves under `app/data/databases`
with legacy relative URL compatibility; external database paths are unchanged.

Check the new environment, successful dependency check, and
`frontend/dist/index.html`. No Docker, SQL or Azure service is required.

## 3. Prepare real inputs and report collections

```powershell
npm run prepare
```

This runs the three preparation modules under `app.scripts` sequentially:

1. World Bank numerical indicators and BoC-BoE default-history labels (1990-2025).
2. Reviewed India/Kenya/Pakistan citation PDFs, extracted with physical page numbers.
3. Historical World Bank country-report corpus with publication/disclosure metadata.

Verify:

| Location | Purpose |
| --- | --- |
| `app/data/raw/local-simulator/wdi-snapshot.json` | Nine numerical model inputs |
| `app/data/raw/local-simulator/BoC-BoE-Database-2026.xlsx` | Supervised default-outcome labels |
| `app/data/raw/local-simulator/inputs.json` | Version, scope and integrity metadata |
| `app/data/scenario-evidence/index.json` | Country-scoped citation passages/PDF references |
| `app/data/scenario-corpus/reports.json` | Dated historical report text for the second model |

A **corpus** is a collection of documents used as a dataset. Historical report text
trains the second model; the few recent citation PDFs serve the summary and cannot
train it alone. Downloads can take time; let them complete and reuse checkpoints.
Record actual report/country/year coverage, not a promised fixed document count.
If a matching prepared run already exists, verify its input paths/hashes and reuse
it instead of redownloading. A short dashboard snapshot cannot replace long history.

## 4. Train both models, then exit

```powershell
npm run train
```

The structured pipeline evaluates its event-rate/logistic/gradient-boosting
candidates, selects on validation data and separately refits for latest-data
research estimates. The second supervised logistic model combines the numerical
inputs with TF-IDF report text and has a matched numerical-only comparator.
Train on the local CPU; no language-model download or Azure ML job is involved.
Retain chronological splits, report availability dates and preprocessing boundaries.
Do not tune on the test period or invent a higher stressed score.

Verify under `ml/artifacts/local-simulator/`:
`latest_research_model.joblib`, matching `frontend_predictions.json`,
`text_enhanced_model.joblib`, `metrics.json`, `text_metrics.json`,
`local-run.json` and `text-run.json`. Report model/dependency versions, dataset/corpus
hashes, dates, split row/default-event counts and measured evaluation results.
Prior text results did not improve Brier score; do not assert improved accuracy
unless this run demonstrates it. Refit artifacts are not independently validated
by earlier test metrics. The command must finish without starting a server.

Explicit alternative inputs/output are supported through the underlying launcher,
for example `npm run train -- --snapshot PATH --default-workbook PATH --output PATH`.
Never load untrusted artifacts or replace the reviewed deployment JSON.

## 5. Start the locally hosted app

```powershell
npm start
```

Open <http://127.0.0.1:8000/simulator?country=IND>. Keep its dedicated terminal open.
Startup builds the frontend and reuses saved models; it does not download data or
train. If port 8000 is occupied, use `npm start -- --port 8001` and adjust checks.
Do not kill unrelated processes. For live source reload use `npm run dev` instead;
that runs Vite on 5173 and the model API on 8000.

## 6. Run the automated checks

In another root terminal:

```powershell
npm run check
```

This checks the command runner, frontend tests/build, and backend/ML tests using
isolated synthetic fixtures. Optional notebook checks need
`ml/notebooks/requirements.txt`. Report skipped checks, failures and runtime used.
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
Save an example under ignored `app/data/scenario-verification/`.

In the browser check map/country selection, indicators, shock controls, both
estimates, citations, country changes clearing prior results, and JSON download.
If browser tools are unavailable, report exactly which manual checks remain.
Missing text/evidence is a partial result, not complete setup. Diagnose it and
continue independent Azure assessment without fabricating outputs.

## 8. Record the restart command

Future sessions only need `npm start` (or `npm run dev` for development). Record any
nondefault `--port`/`--output` arguments. Leave the working server running for the
user; Ctrl+C stops it. Do not retrain on every start. Preserve input/model paths
and restart after artifact changes. Then perform the Azure assessment below.

## 9. Inspect Azure after local setup (read-only)

Now determine what this project can **actually reuse in Azure**. Do not stop with
an inventory copied from old documentation. Check private network connectivity,
configured key-based access and live metadata where available, then distinguish
service access from application integration. A private endpoint supplies the
network path; the service key/connection string authenticates the data request.

### 9a. Find configured access without exposing keys

Use existing ignored local settings/environment variables and server-side app
settings. Ask the user to populate a named local setting only when it is missing;
never ask for keys in chat, print them, paste them into commands, or commit them.
Check presence without displaying values. Do not dump `.env`, process environment,
App Service setting values, connection strings, SDK debug logs or CLI `--debug`.
For example, `[bool]$env:AZURE_STORAGE_CONNECTION_STRING` reports only whether the
CLI connection string is present in this terminal; it does not test the key.

Assess each service's own endpoint and credential separately:

| Service | Access to check |
| --- | --- |
| Blob/ADLS | Account-specific key or key-bearing connection string and the matching normal service endpoint; keep the two storage accounts distinct |
| Cosmos DB | Verified API/endpoint plus its account key/connection string; select the matching SDK |
| Optional Azure OpenAI | Endpoint/deployment and API key, only if that later feature is actually selected |
| Hosted app | Existing server-side key settings and outbound private connectivity; do not assume a successful Windows check proves either |

These are credential requirements, not proof that similarly named settings are
already consumed by the code. In particular, the current prediction Blob adapter
uses `DefaultAzureCredential`; record key-based client configuration as a code gap.
Cosmos/scenario storage adapters also remain to be implemented. Do not implement
those cloud changes during this assessment.

### 9b. Verify the private network path

Use normal service hostnames with private DNS resolution, not a hard-coded private
IP or a manually substituted `privatelink` hostname. For each configured hostname:

```powershell
$VegaServiceHost = "<configured service hostname only, with no scheme or credentials>"
Resolve-DnsName $VegaServiceHost
Test-NetConnection -ComputerName $VegaServiceHost -Port 443
```

Confirm the resolved address matches the expected private endpoint and that this
Windows computer has the existing VPN/corporate/VNet route. Where ADLS uses both
Blob and DFS APIs, inspect both endpoints. DNS/TCP success alone does not prove an
authenticated SDK operation. Separate DNS/route/TLS problems from invalid keys,
service-level access restrictions and missing application code. Do not enable
public access, edit DNS/firewalls or create networking resources as a workaround.

For the hosted app, inspect the existing **outbound VNet integration**, private DNS
and routing to the data services if metadata is available. An inbound private
endpoint on the web app does not itself establish outbound access. If Windows has
no private route, finish local work and report where private-network checks must
run; do not request role assignments as the remedy.

### 9c. Inspect resources and perform read-only key-based checks

When Azure CLI management discovery is available, inspect the existing session:

```powershell
az version
az account show --query "{name:name,id:id,tenantId:tenantId,state:state}" -o json
az account list --query "[].{name:name,id:id,isDefault:isDefault,state:state}" -o table
```

Use the existing login for management metadata only. If it is unavailable or lacks
management access, do not block key-authenticated data checks on `az login` or an
RBAC grant. Use the already configured endpoints/keys from the private network and
mark inaccessible management details **unverified**. Permission denied or missing
management visibility does not establish that a service is absent.

Use `.github/AZURE_SERVICES.md` as discovery hints:

| Documented candidate | Intended role to verify |
| --- | --- |
| Resource group `wbg-poc-rg` | Existing project resource inventory |
| App Service `sovernriskAI`, plan `ASP-wbgpocrg-afce` | React/FastAPI hosting and available runtime/compute |
| ADLS Gen2 `sovernriskai` | Versioned raw/curated numerical datasets and labels |
| Blob `sovernriskaiv1` | PDFs, corpus exports, model bundles and prediction JSON |
| Cosmos DB `wbgpoc-cosmosdb` | Proposed metadata, country/report chunks and durable scenario records |
| ML workspace `sovernriskAI-diviml` | Optional future managed training; inspect its actual datastores/compute |
| Workspace `wbgpoc-azml` | Another documented workspace; do not select by name alone |
| Application Insights `sovernriskAI`, Key Vault `wbgpocrgsovdiv6922738757` | Existing telemetry and secret configuration, if already accessible; do not make Key Vault adoption a prerequisite |
| Foundry account `wbgpoc-foundry` | Ownership/access/model deployments unverified; optional generated narrative only |
| PostgreSQL `sovernriskai-server` and private networking | Existing legacy SQL routes; not needed for local scenario execution |

For management commands, select the project subscription from documentation and visible accounts.
Pass `--subscription` explicitly; do not assume the default is correct. Use actual
discovered groups/names for detailed commands. For example:

```powershell
$VegaSubscriptionId = "<verified project subscription ID>"
$VegaResourceGroup = "<verified resource group>"
az resource list --subscription $VegaSubscriptionId --resource-group $VegaResourceGroup --query "[].{name:name,type:type,location:location,id:id}" -o json
```

Perform these read-only checks using current CLI help when needed:

- **Hosting:** `az webapp show`, `az appservice plan show`, and
  `az webapp config show`. Select state, runtime, plan SKU/capacity, hostname,
  outbound VNet integration and network metadata. Inspect settings **names only** with
  `az webapp config appsettings list --query "[].name"`. Do not print or save
  setting values, keys, connection strings, tokens or publish profiles.
- **Storage:** use `az storage account show` for HNS/endpoints/network metadata
  only if management access exists. Test a read-only container/blob metadata list
  with the existing connection string/key using an SDK or CLI environment-based
  authentication. For example, after the user has privately configured the
  correct account's `AZURE_STORAGE_CONNECTION_STRING`, run
  `az storage container list --auth-mode key --query "[].name" -o json`.
  Require an explicitly supplied credential before the call; do not let CLI try
  to retrieve account keys through the management plane. Do not use
  `--auth-mode login`, list/regenerate account keys, or put secrets in arguments.
  Select only names/nonsecret metadata. A list operation is not write validation;
  do not upload as a probe or infer hosted-app access from Windows success.
- **Cosmos:** use `az cosmosdb show` for API/network metadata if permitted. For
  data checks use the configured endpoint/account key with the matching SDK,
  reading database/container metadata only. Record tested operations, partition
  keys and indexing metadata where accessible. If the SDK is unavailable, report
  the missing dependency or install the appropriate local inspection dependency
  without changing the app's runtime contract. Do not list keys or role assignments.
- **Credential wiring:** record setting **names**, the service/account they target,
  and whether Windows and hosted code actually consume them. Use separate
  credentials for different services/accounts; do not assume keys are interchangeable.
  Do not add role assignment requirements or convert this setup to managed identity.
- **ML:** inspect `az extension list`; install the local `ml` CLI extension only if
  needed/allowed by the workstation. Use `az ml workspace show`, `az ml compute list`
  and `az ml datastore list` with the verified workspace/group/subscription.
  Select only state, compute type/SKU, storage account/container and
  authentication-type/network metadata; do not request datastore credentials/workspace
  keys. Confirm actual bindings instead of assuming `workspaceblobstore` points
  to either named project account. Do not start compute or submit jobs.
- **Optional AI and supporting services:** inspect cognitive-account kind,
  ownership/access and deployment metadata with `az cognitiveservices account show`
  and `az cognitiveservices account deployment list` if permitted. Check existing
  telemetry/already configured secret references and private paths through metadata
  only. Do not require Key Vault permissions or invoke a model during this assessment.

Label each finding **verified usable for the tested operation**, **exists but
blocked**, **documented only/unverified**, or **not found in the verified scope**.
Record UTC verification time and the command/evidence. Do not infer App Service
data access from a successful Windows call. If hosted credential wiring, writes,
throughput, quotas or hosted private connectivity were not tested, state that.

## 10. Explain what is needed to run the whole simulator on Azure

Inspect `app/scripts/package_app_service.py`, `startup.sh`, `requirements.lock`,
`pyproject.toml`, both manual deployment workflows, the scenario config/loader and
storage services. Produce a gap assessment; **do not implement or deploy this stage**.

Cover each component below, distinguishing resources from missing code/config:

| Component | Assessment required |
| --- | --- |
| Web/API hosting | Can the existing App Service/plan serve this workload? Verify runtime/SKU; identify any evidence needed before recommending a change. |
| Both model scorers | Current ordinary package excludes `ml/`, model binaries and optional scenario dependencies. Explain the package/dependency changes needed for lightweight inference, or justify a separate serving target. Do not claim redeploying the current ZIP enables scenarios. |
| Model/data delivery | Versioned Blob artifacts, matching numerical snapshot/bundle, corpus and evidence index, trusted hashes and compatible dependencies. Identify a key-authenticated startup/local-cache approach over the private endpoint and readiness checks. The existing prediction Blob adapter needs a key-auth code change. Windows absolute paths in manifests must be replaced with hosted configuration. |
| Durable state | Current scenarios/history write local files. Explain Blob/Cosmos adapters needed for durable audit/export and metadata/chunks, including partition keys, retry/completion/version handling and multi-instance behavior. An account's existence is not an implemented adapter. |
| Authentication/networking | Endpoint and key/connection-string setting names for each service; actual SDK credential support; server-side secret injection; private endpoint approval, DNS, Windows routing and App Service outbound VNet connectivity. Do not require data-plane role assignments. |
| Training and refresh | Local training can remain the first release path. Azure ML is needed only if training/preparation is moved to managed jobs; assess reuse of existing workspace, data bindings, environment and CPU compute before proposing new resources. Never train in web requests. |
| Explanation/retrieval | Existing extractive citations and TF-IDF prediction require no Foundry/OpenAI deployment. LLM narrative, embeddings/vector search and OCR are optional future features; recommend them only for a concrete unmet requirement. |
| Legacy SQL | Identify remaining SQL-backed routes and health probes. Preserve or explicitly plan their migration; changing settings to Cosmos does not perform it. |
| Operations/release | Monitoring/readiness, refresh/version rollback, required configuration names and existing manual deployment/OIDC path. Account for artifacts excluded from Git; pushes alone do not deploy. |

For each gap specify: reuse existing resource / configure key settings or networking /
implement adapter or packaging / provision only if no suitable resource exists.
Prioritize the smallest path that preserves the working local behavior. Keep
cloud hosting readiness separate from model-quality/production-probability approval.
Do not make up resource sizing, pricing, quota or deployment availability.

Discovery and report writing are authorized. Do not create/scale services, assign
roles, alter settings/firewalls/throughput, upload cloud data, start cloud compute,
dispatch GitHub deployment workflows, or deploy from this runbook.

## 11. Required final handoff

Save the completed report to
`app/data/scenario-verification/copilot-local-azure-report.md` and summarize it in chat.
Use these sections so the user can act on it:

1. **Local result:** commit/environment, completed/failed steps, app/data/report paths,
   both model versions, coverage/event counts, actual evaluation metrics and limits.
2. **How to use it:** running URL and terminal, exact restart command, exported
   example and API/browser checks completed versus outstanding.
3. **Azure resources we can use now:** table with actual name, subscription/group,
   intended role, verification time, key-auth/access/network evidence and status.
4. **What is still needed:** separate tables for existing-resource configuration,
   missing application code, any justified new resources, and optional later work.
   Identify the affected service/runtime, missing setting or network path and owner
   action for each blocker. Keep management visibility gaps separate from data access.
5. **Ordered Azure rollout proposal:** smallest sequence from reviewed artifacts
   through storage/scorer integration, staging verification and manual release.
   Mark untested operations and decisions requiring authorization; do not execute.

The handoff must answer: **What works locally? Which existing Azure resources can
we reuse? What exact code, key configuration, network access or additional services are
still needed to run this complete simulator on Azure?** If Azure access is blocked,
give an honest partial inventory and next checks rather than claiming readiness.

## Reference links

- [Local setup and simulator details](../docs/use-cases/use-case-1-local-demo.md)
- [Documented Azure inventory](AZURE_SERVICES.md)
- [Azure architecture handoff](../docs/AZURE_HANDOFF.md)
- [Azure CLI App Service settings](https://learn.microsoft.com/en-us/cli/azure/webapp/config/appsettings?view=azure-cli-latest)
- [Azure CLI ML datastores](https://learn.microsoft.com/en-us/cli/azure/ml/datastore?view=azure-cli-latest)
- [Azure CLI Storage container authentication](https://learn.microsoft.com/en-us/cli/azure/storage/container?view=azure-cli-latest)
- [Storage private endpoints and DNS](https://learn.microsoft.com/en-us/azure/storage/common/storage-private-endpoints)
