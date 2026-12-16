# Copilot implementation runbook: Blob + Cosmos, no PostgreSQL

Selected December 2, 2026. Execute this in **Copilot Agent on Windows VS Code**
after the local baseline in [COPILOT_LOCAL_SETUP.md](COPILOT_LOCAL_SETUP.md).
This authorizes repository code/configuration/test changes for the migration.
It replaces the earlier instruction to produce only an Azure gap assessment.
Deployment, cloud provisioning and live data-copy operations remain separate.

**Outcome:** the app uses Blob/ADLS for versioned files and Cosmos DB for queryable
application state. The runtime, setup, tests and health checks require neither
PostgreSQL nor SQLite. Existing PostgreSQL resources/data are left untouched.
The current code has NOT completed this migration just because this file exists.
Cosmos DB for NoSQL can still use its SQL-style query syntax; the dependency being
removed is the relational database/ORM/session stack, not Cosmos query support.

## Rules and completion boundary

- Preserve the seven top-level project folders, minimal frontend, user edits,
  `.env`, raw inputs, model artifacts and reviewed deployment prediction JSON.
  Use a feature branch. Keep unrelated RFP planning out of the migration commit.
- Implement the changes below; do not stop after editing settings/docs or listing
  missing connections. Continue code/unit-test work without live Azure access.
  Separate code completed, local checks passed, live reads verified, live writes
  verified and hosted deployment verified in the final handoff.
- Use existing **account keys/connection strings and private endpoints**. Do not
  introduce managed identity/data-plane role assignments as requirements. Existing
  GitHub deployment authentication is separate and must remain unchanged.
- Keep secret values in ignored local configuration or existing server-side app
  settings. Inspect names/presence, never print values, dump `.env`, ask for keys
  in chat, or put keys in source/CLI arguments/logs/frontend bundles.
- Discovery is read-only. Do not create databases/containers, alter partition or
  vector policies/throughput/firewalls/DNS, start compute/jobs, upload into existing
  datasets, copy SQL records, delete resources, or dispatch deployment workflows.
  Prepare a concrete destination/write plan before any live write test or publish.
  Use only an exact app-owned test scope the operator has confirmed. Never write
  test records into externally managed report/country containers by assumption.
- Use real compatible inputs for integration checks, isolated synthetic SDK fakes
  for offline tests, and explicit unavailable states for missing data. No fabricated
  scores, SQL fallback or silent substitution with an old packaged prediction file.
- Preserve model features, dates, publication cutoffs, hash checks, baseline
  reproduction, research labels and flat/decreasing responses. Do not retrain just
  to change storage. Text TF-IDF prediction is separate from citations/LLM prose.
- This is Use Case 1 storage/runtime work, not implementation of the RFP assistant,
  other use cases, new economic predictors, vector search or model calibration.

## 1. Record the baseline and audit every active SQL dependency

Read the main runbook, `.github/copilot-instructions.md`, `docs/PROJECT.md`,
`docs/PROJECT.md#architecture-decision-history`, `docs/MODEL_CARD.md`, `docs/AZURE_HANDOFF.md`,
`.github/AZURE_SERVICES.md`, API schemas, root npm tooling and packaging workflows.
Latest instructions here supersede older SQL/assessment-only guidance.

Reuse an already verified local run. Otherwise complete the main runbook's local
setup/preparation/training and record the models, input hashes and 12 country/shock
results. Preserve that record for comparison after storage changes.

Audit with `rg`, then follow imports/callers rather than changing connection strings:

```powershell
rg -n "sqlalchemy|psycopg|alembic|DATABASE_URL|TEST_DATABASE_URL|get_db|get_engine" app .github pyproject.toml
```

Current migration owners include:

| Area | Code to inspect and replace |
| --- | --- |
| API/health/session dependencies | `app/backend/app/api/routes.py`, `api/debt_reports.py`, `api/live_world_bank.py`, `db/session.py`, `main.py`, `core/config.py` |
| Country/observation/report/prediction queries | `app/backend/app/services/observations.py`, `map_data.py`, `reports.py`, `predictions.py`, `debt_reports.py`, `report_rag.py` |
| Scenario history/export and evidence | `app/backend/app/services/scenarios.py`, `scenario_evidence.py`, `app/backend/app/api/scenarios.py` |
| Ingestion/refresh/audits | `app/backend/ingestion/cli.py`, `pipelines/storage.py`, `pipelines/runs.py`, source pipelines |
| Publication/training entry points | `ml/publish_local_predictions.py`, `ml/prediction_bundle.py`, `ml/run_training.py`, `ml/notebooks/` |
| Build/tests/release | `app/backend/scripts/package_app_service.py`, `startup.sh`, root dependencies, `app/backend/tests/conftest.py`, CI workflows |

List routes and request/response shapes before changing them. Preserve country
lookup/paging, indicators/history/CSV, coverage/freshness, comparison, country
reports, debt-report discovery/process/questions, model status/map and scenario
run/history/export semantics. Preserve intentionally unavailable prediction targets.

## 2. Verify existing Azure namespaces and the private path

Use these documented names as discovery hints, not proof of current connectivity:

| Resource | Intended responsibility |
| --- | --- |
| App Service `sovernriskAI` | Existing React/FastAPI host |
| Blob `sovernriskaiv1` | Model bundles, prediction JSON, PDFs, extracted files and complete scenario audit JSON |
| ADLS Gen2 `sovernriskai` | Immutable numerical downloads, label workbooks, training snapshots and lineage |
| Cosmos DB `wbgpoc-cosmosdb` | Catalog/version metadata, queryable country/report/chunk data and run/refresh indexes |
| Azure ML `sovernriskAI-diviml` | Existing workspace; inspect actual datastore bindings if later used for training |

Earlier user evidence mentioned Cosmos database `wgi_wdi`, containers `wb_reports`
and `wgi_wdi_risk_scores`, and `/iso3` partitioning. These are **unverified hints**.
Inspect actual database/container metadata, API, partition keys, relevant document
field names and ownership before choosing a mapping. Previously proposed `vega`,
`catalog`, `country-state` and `report-chunks` are placeholders, not instructions to
create resources. Reuse compatible existing containers through schema adapters.
Keep externally managed source collections read-only; identify any missing
app-owned destination as a resource gap while still completing offline code.

Use normal service hostnames, private DNS and the existing VPN/VNet route:

```powershell
$StorageHost = "sovernriskaiv1.blob.core.windows.net"
Resolve-DnsName $StorageHost
Test-NetConnection -ComputerName $StorageHost -Port 443
```

Repeat for configured Cosmos and required ADLS Blob/DFS endpoints. Check that
addresses match approved private endpoints. For hosting, verify App Service
**outbound VNet integration**, routing and private DNS independently of Windows.
An inbound private endpoint on the web app does not establish outbound access.
DNS/TCP success is not authenticated SDK read/write verification. Do not enable
public access or change networking as a workaround.

Optional Azure CLI management discovery can inspect resource metadata/settings
names only; lack of that access does not invalidate key-based data access. Do not
retrieve/list/regenerate account keys or require an Entra login for SDK key access.

## 3. Implement the configuration contract and service clients

Add and consume the actual settings in `Settings`, `.env.example` and validators.
The following table is a **contract to implement**, not already supported fields:

| Caller → destination | Setting names and purpose |
| --- | --- |
| Local API / App Service → `sovernriskaiv1` | `AZURE_STORAGE_CONNECTION_STRING` (secret); `BLOB_MODELS_CONTAINER`, `BLOB_REPORTS_CONTAINER`, `BLOB_RUNS_CONTAINER` select verified existing namespaces |
| Data preparation/publisher → `sovernriskai` | Separate `DATA_LAKE_CONNECTION_STRING` (secret) and `BLOB_DATA_CONTAINER`; never reuse the other account's key implicitly |
| Local API / App Service → Cosmos | `COSMOS_ENDPOINT`, `COSMOS_KEY` (secret), `COSMOS_DATABASE`, and configured container names for catalog/country data/chunks/runs/ingestion status |
| Prediction reader → reviewed Blob bundle | `PREDICTIONS_BLOB_URL` identifies the object; it is not an access key |
| Model loader → trusted version | A versioned model-manifest Blob reference plus required trusted model SHA-256 values; resolve existing `SCENARIO_*_FILE` values to verified cached files internally |
| Optional existing report-generation API → Azure OpenAI | Existing endpoint/key/chat-deployment settings only if that feature is selected; no embedding deployment is required for TF-IDF or extractive citations |

Choose explicit configured names for the logical Cosmos container roles, document
their mapping and partition keys, and implement them consistently. Multiple roles
can share a compatible app-owned container using a type discriminator. Do not map
an incompatible external collection by silently changing its schema or partitions.

Use small client/repository modules under `app/backend/app/storage/` (or an equally
clear backend package). Implement Blob connection-string clients and the Cosmos
SDK matching the verified API; `azure-cosmos` applies to NoSQL. Reuse SDK clients
through the app lifetime with bounded timeouts/retries. Keep secrets as protected
settings and sanitize failures. Validate endpoint/account matching, particularly
when selecting a Blob URL using one of two account credentials.

Use explicit runtime configuration for Azure storage. Missing/invalid Azure
configuration must fail readiness with a useful nonsecret error, never try SQL.
Keep the existing frozen-file demo as an explicitly selected offline development
path if needed; it must not become a silent durable-storage fallback in Azure.
Local training inputs/output files and disposable caches remain supported.

## 4. Implement Blob/Cosmos repositories and versioned publication

Implement storage operations before routing HTTP handlers to them:

- **Blob/ADLS:** immutable versioned snapshots, labels, PDFs/extracted pages,
  corpus/model files, metrics, prediction bundles and complete audit JSON. Use
  content hashes, schema/version metadata and retry-safe object names. Respect
  size limits and trusted-host checks. Keep files out of Cosmos when Blob is the
  appropriate source of large immutable payloads.
- **Cosmos:** catalog and version references, country/report/chunk metadata,
  necessary queryable numerical/prediction records or snapshot indexes,
  ingestion/processing status and country-scoped scenario/run indexes. Include
  IDs, country, dates, schema version, model/dataset references and availability.
  Keep public API field names/types stable through serializers rather than ORM
  objects. Define stable IDs; do not invent collision-prone numeric ID conversions.
- **Queries:** point reads use actual item ID and partition key. Scope report/run
  queries by country, parameterize values, preserve sorting and paging, and handle
  SDK continuation tokens. Do not assume offsets and continuation tokens are
  interchangeable; preserve the existing API contract through an explicit adapter.
  Avoid scans of all report bodies or all observation history per request.
- **Completion/recovery:** Blob and Cosmos writes are not one atomic transaction.
  Publish immutable objects first, then metadata, then a complete-version/current
  pointer. Readers select complete versions. Use ETag conditions for mutable
  pointers, idempotent retries and recorded partial/failure status. A failed refresh
  must not erase the previous valid data or turn missing values into zeros.
- **Existing data:** adapt verified source schemas. Preserve publication/disclosure
  dates, page references, explicit nulls, provenance and existing vector metadata.
  Do not generate new embeddings or mix unknown embedding spaces to make retrieval
  appear complete. Country-scoped lexical retrieval is sufficient for this change.

Replace the identity-only `prediction_blobs.py` client with implemented key-based
configuration. In Azure mode make the source selection explicit: a packaged/local
JSON must not silently override an intentionally configured Blob bundle. Preserve
the reviewed JSON as a separate offline/release artifact, without replacing bytes.

## 5. Wire every API, report, scenario and ingestion path without SQL

Refactor dependencies/services onto repositories. Complete the route inventory
from phase 1; do not merely bypass `/health` or replace one prediction reader.

1. Replace `Db`, `get_db`, ORM queries/entities and SQL error handling in active
   request paths. Cosmos/Blob exceptions map to stable, sanitized API errors.
2. Replace `/health` SQL `SELECT 1` with truthful storage/config readiness. Keep
   cheap liveness separate from dependency readiness where useful. Preserve the
   frontend's health contract and distinct model readiness; do not report ready
   when required storage/model artifacts are unavailable.
3. Move report PDFs/extracted files to Blob and metadata/page chunks to Cosmos.
   Keep country scoping, source URLs/dates, citations, process/discover states and
   retry behavior. Reuse the existing lexical/optional report-generation logic
   through repository data instead of SQL sessions.
4. Persist complete scenario audit/export JSON in Blob and its run index/status
   in Cosmos. History uses that index; exports return the actual stored record.
   Test partial writes and restart/multiple-worker behavior. A local cache is not
   the durable audit source in Azure mode.
5. Retain World Bank live reads and their explicit null/date/cache behavior.
   Frozen model inputs still come from the model's exact snapshot, not whatever
   live WDI values or newer Cosmos records happen to be available.
6. Refactor ingestion, refresh/audit helpers and publication commands to Blob/
   Cosmos. Preserve versioning, revisions, failed-refresh recovery and counts.
   Default training/preparation stays local and does not upload automatically.
   A publish command must show a nonsecret plan and use an explicit apply step.
7. Replace optional notebook SQL-load cells with an explicit disabled-by-default
   Azure publication path or archive them. Keep pure file extraction and model
   training usable without any SQL imports/dependencies.

Existing SQL-held data is not copied automatically. Prefer verified existing Blob/
Cosmos data or the reviewed snapshots. Identify missing data instead of querying
PostgreSQL as a temporary fallback. Leave the old server and its stored data intact.

## 6. Load both hosted models and retire active SQL packaging/dependencies

Implement startup hydration of a **trusted, versioned** model/data manifest from
Blob. It must bind the numerical model, prediction bundle, frozen snapshot,
text-enhanced model/corpus, evidence version, schema and dependency versions.
Use operator-supplied trusted digests; a hash downloaded beside an arbitrary
untrusted joblib is not sufficient trust. HTTP bodies cannot choose artifact paths.

Download to a disposable cache, verify hashes/limits/schema, atomically publish
complete cache files and reproduce baselines before readiness. Load models once
per process, not per request. Do not train during startup/HTTP requests. Keep
model-version changes explicit and recover to a reviewed complete version.

Update `app/backend/scripts/package_app_service.py`, startup, dependencies and tests so the
package includes the required inference code (`ml` inference/features and any
`app.paths` support) and compatible lightweight scenario dependencies. Exclude
raw data, local binaries, credentials, virtual environments and `test_junk`.
Do not ship unrelated heavyweight research tools simply to enable inference.

After active imports are removed, archive the old SQL-only ORM/session/migrations,
publishers and obsolete setup material under `app/backend/.local-archive/legacy/postgresql/` as
appropriate. Remove SQLAlchemy/Alembic/psycopg from active runtime dependencies and
their CI/database-service prerequisites. Do not archive reusable HTTP connectors
or the current model pipeline. Archive `app/alembic.ini` when no longer active,
retaining necessary npm/Python manifests. Update package discovery and lockfiles.

Stop reading/requiring `DATABASE_URL` and `TEST_DATABASE_URL` in the new app. A
stale setting must not cause any SQL connection attempt. Remove them from active
examples/instructions, not from the user's actual cloud settings automatically.
Removing the old App Service setting can be a later manual cleanup after cutover;
do not delete/decommission the PostgreSQL resource as part of code migration.

## 7. Verify with no SQL installation, service, emulator or cloud writes

Keep root commands `npm run setup`, `prepare`, `train`, `start`, `dev`, `check` and
`package`. Add `npm run storage:check` as an implemented **read-only** configuration/
DNS/SDK-read diagnostic. Document the exact Azure-mode startup and publishing plan.
Do not add manual Python-command chains to the normal npm startup experience.

Replace SQL fixtures with injected in-memory repository/SDK fakes (not SQLite).
Archive obsolete SQL-specific tests only after replacing their behavior coverage:

- Same route contracts, paging/order, null/revision handling, CSV and reports.
- No SQL imports/connections at startup or request time, even if a poisoned
  `DATABASE_URL` is present. Smoke-test a fresh package environment without SQL
  libraries installed. No fallback to packaged/SQL data on configured Blob failure.
- Key-based SDK construction/account validation, secret redaction, invalid/stale
  inputs, missing partitions/documents, denied/private-network reads and timeouts.
- Version completion, ETag conflict/retries, incomplete publication and preserved
  previous data. History/export byte/content consistency after restart.
- All baseline/hash/schema checks and both models' same-input results/citations.

Rewrite backend CI to remove its PostgreSQL service and Alembic commands. Keep
Windows/Linux coverage, frontend checks, no-SQL packaging smoke tests and the
existing manual-only deployment guards. Run `npm run check` and `npm run package`.
If live credentials/networking are missing, these offline checks must still work;
report live checks blocked rather than claiming the integration was verified.

## 8. Verify existing Azure reads, then prepare the controlled live write plan

Guide the operator to populate missing key settings privately in ignored local
configuration. Read-only diagnostics first: actual account/namespace mapping,
normal-host private DNS, SDK metadata reads, model manifest/object reads and local
hash/cache validation. Verify each caller/network independently. Existing external
source containers remain read-only.

Before a real publish/write test, provide the exact existing app-owned test
containers/prefixes, versions, proposed operations and cleanup/rollback plan. Do
not run it without that scope being confirmed. Do not auto-create missing cloud
resources; record the required namespace/partition/throughput decision for the owner.

When live write testing is authorized, verify upload → complete-version publication
→ API read → scenario save → history → export on the designated test scope.
Run the same 12 IND/KEN/PAK scenarios using identical model/input versions. Confirm
both models, citations, persisted results after restart, and no PostgreSQL traffic.
Do not erase old SQL or external source data. Keep cloud and local outcomes separate.

## 9. Deliver the code, settings map and manual Azure cutover instructions

Update `.github/copilot-instructions.md`, `.github/AZURE_SERVICES.md`, README,
layout/local setup docs, `.env.example`, project state, decisions and model card
status accurately. Remove obsolete claims that SQL is the desired storage target.
Keep honest research/model limitations. Push the tested feature branch and inspect
CI; merge main only when requested. Do not deploy as part of source delivery.

Write `app/backend/data/scenario-verification/copilot-local-azure-report.md` with:

1. Code changes and active SQL paths/dependencies removed versus any remaining gap.
2. Verified existing services, database/container names, actual partition keys,
   caller/network access and evidence dates. Separate confirmed facts from hints.
3. A caller → destination → setting-name table matching the **implemented** code,
   including which values belong in local `.env` and App Service App settings.
   Explain file paths/hashes versus credentials. Never include actual secret values.
4. Models/input hashes, tests/build/package results, and exact local npm commands.
5. Read-only/live-write/hosted checks actually completed and blocked checks.
6. A reviewable publication/cutover/rollback sequence, missing owner-created
   namespaces/configuration, then manual deployment and post-release checks.

Completion requires a no-SQL app path, not merely a connection checklist. If code
is implemented/tested but live Azure reads/writes or deployment are pending, say
exactly that. This runbook does not establish production probability calibration.

## Primary references

- [Blob Python connection-string clients](https://learn.microsoft.com/en-us/azure/storage/blobs/storage-blob-python-get-started)
- [Cosmos DB Python SDK](https://learn.microsoft.com/en-us/python/api/overview/azure/cosmos-readme)
- [Cosmos query pagination](https://learn.microsoft.com/en-us/azure/cosmos-db/nosql/query/pagination)
- [Private endpoint and DNS behavior](https://learn.microsoft.com/en-us/azure/storage/common/storage-private-endpoints)
- [App Service environment variables](https://learn.microsoft.com/en-us/azure/app-service/configure-common?tabs=portal)
