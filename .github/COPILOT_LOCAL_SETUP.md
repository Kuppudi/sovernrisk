# Copilot runbook: local simulator, both models, then Azure assessment

Use this file with **GitHub Copilot Agent in VS Code on the Windows computer**
where the app will run. Execute the steps; do not respond with another setup plan.
The objective is a verified local simulator followed by a factual Azure readiness
report. This runbook does not deploy or change Azure resources.

## Start here

1. Open the actual repository folder in VS Code: the folder containing
   `pyproject.toml`, `frontend/`, `ml/` and `scripts/`.
2. Open Copilot Chat, select **Agent**, and use a session on this computer.
3. Attach this file or tell Copilot:

   > Read .github/COPILOT_LOCAL_SETUP.md and execute it in order on this Windows
   > checkout. Prepare the data and reports, train both models locally, verify the
   > simulator, then inspect Azure and give me the resource and implementation gap
   > report required at the end. Continue through routine setup and fixes.

All shell examples below are **PowerShell**, run from the repository root.
Use VS Code's terminal and the project's `.venv`; no notebook, Docker, local
database, Azure compute or hosted model API is needed for local training.
Required local tools are Git, Python 3.13 and Node.js 22.12+ or 24 LTS. Azure CLI
is useful for final management discovery when available/permitted, but it is not
required for key-authenticated service access. Check installed tools first.

## Execution rules

- Read `.github/copilot-instructions.md`, `docs/PROJECT_STATE.md`,
  `docs/DECISIONS.md`, `docs/MODEL_CARD.md`, `ml/README.md`,
  `docs/use-cases/use-case-1-local-demo.md`, `.github/AZURE_SERVICES.md` and
  `docs/AZURE_HANDOFF.md`. Recent local-demo decisions supersede older notes that
  say the simulator UI/text model is absent. This runbook's Azure stage is an
  **assessment**, not an instruction to perform the older handoff's migration.
- The confirmed Azure data-access method is **access keys/connection strings over
  private endpoints**, without data-plane role assignments. This supersedes the
  older managed-identity/RBAC instructions. Do not require or recommend assigning
  roles to make this selected access method work. Keep the separate, existing
  GitHub deployment authentication unchanged.
- Preserve user edits, previous training runs, `.env`, and
  `deploy/frontend_predictions.json`. Do not copy fresh results into `deploy/`.
  Keep datasets, PDFs, corpus, model binaries and generated reports out of Git.
- Use real sources. Diagnose failed downloads or insufficient training coverage;
  do not fabricate data, loosen provenance checks, or silently omit the second
  model to declare success.
- Reuse inputs and artifacts only after verifying their paths, hashes, dates and
  compatibility. Do not load an untrusted joblib file. A Mac manifest with absolute
  Mac paths is not a prepared Windows run.
- Execute dependent stages sequentially. Check native command exit codes
  (`$LASTEXITCODE`) and file outputs. Resolve routine reversible setup problems;
  explain an actual blocker and continue independent work when possible.
- Give short progress updates and checkpoint results in
  `data/scenario-verification/copilot-local-azure-report.md` (ignored by Git).
  Record command outcomes and verification times, never credentials.
- If a source fix is needed, use a feature branch and focused checks under the
  repository rules. No automatic commit, push, main merge or Azure deployment is
  required to execute this runbook.

## 1. Verify the checkout and tools

```powershell
Get-Location
git status --short --branch
git remote -v
py -3.13 --version
node --version
npm --version
```

The intended repository is `Kuppudi/sovernrisk`, not `Kuppudi/sovernriskAI`.
Find the matching remote name. If the working tree permits it, switch to `main`
and pull with `--ff-only` from that remote. For example, **only when `origin`
points to the intended repository**:

```powershell
git switch main
git pull --ff-only origin main
```

Do not discard changes or force an update if the checkout is dirty or diverged.
Record the commit actually used. Confirm the three preparation scripts below and
`scripts/run_local_simulator.py` are present before continuing.

## 2. Prepare the Python environment and frontend

```powershell
if (!(Test-Path .venv)) { py -3.13 -m venv .venv }
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip install -r requirements.lock -e ".[dev,scenario]"
.\.venv\Scripts\python.exe -m pip check
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run build
```

Inspect an existing `.venv` before replacing it. Always use its Python explicitly;
activation and PowerShell execution-policy changes are unnecessary. The `scenario`
extra installs the numerical/text training dependencies without extra ML packages
used by unrelated experiments. Confirm `frontend/dist/index.html` exists.

## 3. Download the numerical dataset and default labels

```powershell
.\.venv\Scripts\python.exe -m scripts.prepare_scenario_inputs --start-year 1990 --end-year 2025
```

This downloads and validates inputs; it does **not** train anything:

| Output | Used for |
| --- | --- |
| `data/raw/local-simulator/wdi-snapshot.json` | Nine World Bank numerical model inputs across countries and years |
| `data/raw/local-simulator/BoC-BoE-Database-2026.xlsx` | Historical sovereign default records used to build outcome labels |
| `data/raw/local-simulator/inputs.json` | Dataset scope, file paths and integrity hashes |

Use 1990–2025 for this documented experiment. A 2015–2025 dashboard snapshot is
too short for the historical training split. The command reuses a complete matching
pair and rejects conflicting or incomplete existing inputs. Preserve rejected files;
if necessary choose a new `--output` directory and consistently use its paths below.

## 4. Prepare recent reports for summary citations

```powershell
.\.venv\Scripts\python.exe -m scripts.prepare_scenario_evidence --sources docs/use-cases/scenario-evidence-sources.json
```

Verify `data/scenario-evidence/index.json`, cached PDFs, physical page numbers,
source URLs and India/Kenya/Pakistan evidence coverage. These recent reports supply
the summary's extractive citations. They are separate from the historical training
corpus in the next step.

## 5. Collect the historical report corpus

A **corpus** is a collection of documents used as a dataset. Here it consists of
official historical World Bank country reports converted to readable text, with
country, publication/disclosure dates, source URLs and hashes. The second model
learns text features from this collection alongside numerical data.

```powershell
.\.venv\Scripts\python.exe -m scripts.collect_scenario_corpus --start-year 1990 --query "macro poverty outlook" --query "economic update" --query "country economic memorandum" --query "economic monitor" --query "public expenditure review"
```

Let this command finish; downloads can take time. It caches text and checkpoints
progress. Rerun using the same output to reuse cached downloads after interruption.
Verify `data/scenario-corpus/reports.json` contains readable country-report text
and dated metadata. Record the actual document count, country coverage and date
range. Catalog changes mean counts need not equal the earlier Mac experiment.
Report counts are not the number of independent labeled training examples.

## 6. Train both prediction models on this computer

The launcher below performs both training stages and then starts the app. Run it
in a dedicated VS Code terminal so it can remain open for verification. If valid
matching artifacts for this exact run already exist, verify them and use step 8
instead of retraining unnecessarily. If an existing output contains a different
run, preserve it and use a separate `--output` directory for this run.

```powershell
.\.venv\Scripts\python.exe -m scripts.run_local_simulator --train --train-text --snapshot "data/raw/local-simulator/wdi-snapshot.json" --default-workbook "data/raw/local-simulator/BoC-BoE-Database-2026.xlsx"
```

The first run trains:

1. **Structured default-onset model.** The pipeline evaluates an event-rate
   baseline, numerical logistic regression and histogram gradient boosting,
   selects using validation data, then refits the selected learner for latest-data
   research inference. Inspect the selected model; do not assume its family.
2. **Numerical + text model.** A separate logistic model combines the nine
   numerical inputs and TF-IDF features from dated report text. It is evaluated
   against numerical-only logistic regression on the same report-covered cohort,
   then separately refitted for the demo. It is not an LLM and not a RAG probability.

Both train on the local CPU using Python/scikit-learn. Do not start Azure ML jobs,
install a local language model, train during API requests, or add new predictors.
Retain chronological splits and report availability cutoffs. Do not tune using
test results. Prior text results did not improve Brier score; report this run's
actual comparison without claiming production calibration or causal validity.

Verify these files under `ml/artifacts/local-simulator/` (or the chosen output):

| File | Purpose |
| --- | --- |
| `latest_research_model.joblib` | Selected/refitted structured model |
| `frontend_predictions.json` | Matching local baseline prediction bundle |
| `text_enhanced_model.joblib` | Separate numerical + report-text model |
| `metrics.json`, `text_metrics.json` | Evaluation, cohort coverage and event counts |
| `local-run.json`, `text-run.json` | Trusted model hashes and local file configuration |

Record dependency versions, dataset/corpus hashes, model versions, as-of date,
feature/outcome years, split row/event counts and numerical/text evaluation metrics.
Earlier test metrics do not independently validate the full-history refits.

## 7. Verify the running local simulator

The launcher serves the built frontend and API together:

`http://127.0.0.1:8000/simulator?country=IND`

If port 8000 is occupied, select another port with `--port 8001`; do not terminate
an unrelated process. Use that port consistently for every check. In a second
VS Code PowerShell terminal:

```powershell
$SimulatorBaseUrl = "http://127.0.0.1:8000"
Invoke-RestMethod "$SimulatorBaseUrl/api/scenarios/status"
Invoke-RestMethod "$SimulatorBaseUrl/api/scenarios/presets"
$ScenarioBody = @{ country_iso3 = "IND"; presets = @("growth_slowdown") } | ConvertTo-Json
Invoke-RestMethod "$SimulatorBaseUrl/api/scenarios" -Method Post -ContentType "application/json" -Body $ScenarioBody
```

Require `ready: true`. Then check India (`IND`), Kenya (`KEN`) and Pakistan (`PAK`)
with each preset individually and all three combined: 12 real-data scenario calls.
For each, verify baseline reproduction, finite baseline/stressed probabilities,
the percentage-point delta, input/source years, `text_enhanced.status`, summary,
country-scoped page citations and saved run ID. Preserve flat/decreasing results.
Check `/api/scenarios/runs/{run_id}/export` matches the saved result and record one
actual JSON export under ignored `data/scenario-verification/`.

In the browser, verify map selection, country shortcuts, expandable indicators,
shock controls, both estimates in the summary, changing country clearing the old
result, and JSON download. If browser automation is unavailable, complete the API
checks and explicitly list browser checks still awaiting the user.

The older `/health` route checks SQL; do not install a database to make it pass.
Use `/api/scenarios/status` for this simulator. A missing optional text model or
evidence is a partial result, not full completion of this runbook. Diagnose it
without inventing outputs. Proceed to Azure assessment even if a local blocker
remains, and identify that blocker in the final report.

## 8. Record the restart command

After preparation, future starts reuse the saved models and make no training or
data-download requests:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_local_simulator
```

Include `--output` and `--port` if this run used nondefault values. Keep input,
corpus and model files at their configured paths. Restart the server after artifact
or frontend changes. Leave the working simulator running for the user and report
its terminal/URL; Ctrl+C stops it.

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

Inspect `scripts/package_app_service.py`, `startup.sh`, `requirements.lock`,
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
`data/scenario-verification/copilot-local-azure-report.md` and summarize it in chat.
Use these sections so the user can act on it:

1. **Local result:** commit/environment, completed/failed steps, data/report paths,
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
