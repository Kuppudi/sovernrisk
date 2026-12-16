# VEGA · country economic data and sovereign default-risk research

Read this file, `docs/PROJECT.md`, `docs/PROJECT.md#architecture-decision-history`,
`docs/AZURE_HANDOFF.md`, `ml/README.md` and `docs/MODEL_CARD.md`
before changing the project. The latest decisions below supersede older
PostgreSQL, Docker, dashboard-tab and automatic-merge instructions.

For the requested Windows setup and Blob/Cosmos migration, execute
[`COPILOT_LOCAL_SETUP.md`](COPILOT_LOCAL_SETUP.md), then its mandatory
[`COPILOT_BLOB_COSMOS_MIGRATION.md`](COPILOT_BLOB_COSMOS_MIGRATION.md) phases. They
cover local preparation/verification, actual storage-code migration and an Azure
cutover report. Do not run setup for unrelated tasks or deploy automatically.

For VEGA project evidence, use the separate [project RAG runbook](../docs/VEGA_RAG_COPILOT.md)
to collect and verify the six-country snapshot, then embed and stage it in Cosmos DB.

## Selected storage target · December 2, 2026

The user explicitly wants **Blob Storage/ADLS + Cosmos DB, without PostgreSQL**.
Implement that migration through the Windows Copilot runbook; editing this
guidance does not itself migrate the current SQL code. Replace active SQL-backed
API/health/report/ingestion/history paths, dependencies, tests and CI. Do not add
SQLite as a replacement or leave SQL as a runtime fallback. Preserve offline file
training/the explicit frozen-data demo, existing data/models, and API contracts.
Current SQL and ML-package exclusions below describe the legacy implementation,
not constraints preventing the required storage/inference packaging changes.
Use existing keys/private endpoints. Resource creation/deletion, data copying and
deployment are not implied by code migration; leave the PostgreSQL resource intact.

## Current layout and local commands

Keep only `frontend`, `backend`, `.github`, `docs`, `app`, `ml`, and `test_junk` as
visible top-level directories. Git metadata and necessary root manifests remain.
Use root commands `npm --prefix app run setup`, `npm --prefix app run prepare`, `npm --prefix app run train`, `npm --prefix app start`;
`npm --prefix app run dev` enables Vite/API reload and `npm --prefix app run check` verifies the whole change.
After a pull, use `npm --prefix app run clean` for ignored/untracked Windows leftovers; deactivate
old root environments and stop apps/kernels first. Consolidate only nonconflicting
inputs, preserve exports separately and never delete database sidecars to bypass a
migration check. This local cleanup does not install dependencies or retrain models.
Python lives in `app/backend/.venv`; ingestion is `backend.ingestion`; orchestration is
`app.backend.scripts`; local data is `app/data`; tested notebooks are `app/backend/ml/notebooks`.
Archive only inactive files under `test_junk`; do not import or package them.
Preserve prior models/data and the reviewed `app/backend/deploy/frontend_predictions.json`.
See `docs/DEVELOPMENT.md` before changing paths or saved-run configuration.

## Product and current implementation

- Goal: help users understand a country's economic fundamentals and, after
  validation, its sovereign default risk. Later, explain a real model result
  alongside relevant official country debt-report passages with page citations.
- React/TypeScript/Vite and FastAPI share one existing Azure App Service.
  World Bank frontend data comes from `/api/live/world-bank/...`, with a short
  server memory cache, ten economic/debt indicators and 2015–2025 coverage.
  Store versioned datasets separately for reproducible training.
- Keep the dashboard simple. Select countries on the zoomable, draggable map.
  The right-hand card toggles default risk and GDP growth. Show compact country
  fundamentals inline and retain the history graph's indicator dropdown.
  Keep AI / RAG as a Coming soon card. Country dropdowns, comparison, report
  browsing, data explorer, provenance panels and extra top indicator cards are
  absent from the public UI.
- Production risk models remain unavailable. GDP growth is an economic
  measurement. A future default probability needs a defined event, horizon,
  model version and as-of date. Never fabricate ratings, scores or explanations.
- The configured local demo now shows a minimal map, simulator, expandable
  indicators and summary at `/simulator` and `/`. It uses frozen model data,
  not live WDI reads. See `docs/use-cases/use-case-1-local-demo.md`. Keep the
  ordinary unconfigured/hosted UI behavior and manual deployment boundaries.

## ML beginnings and intended outcome

- Use Case 1 has a runnable local simulator; see the local demo guide. A separate
  ignored local research run is allowed; do not overwrite Windows outputs. India,
  Kenya and Pakistan are demo examples, not an asserted risk ranking. Require a
  trusted hash-pinned latest model, matching frozen snapshot/bundle and baseline
  reproduction. Growth/inflation/debt-service presets are provisional. Preserve
  flat/decreasing responses and frame results as conditional sensitivity. Minimal
  UI, JSON export, audit records and page-cited extractive context are implemented.
  Azure persistence, richer fiscal/debt features and Foundry remain future work.
  Keep ML loading optional and outside ordinary hosted packaging.
- The summary includes a separate supervised numerical + TF-IDF report-text model,
  not an LLM-generated probability. It uses dated country reports and a matched
  numerical-only comparator. The measured experiment has not improved test Brier
  score; keep its experimental label and calibration/selection limits explicit.
  The primary and text model are separate fits/cohorts, so score differences are
  not a clean attribution to text. Use training-time vocabulary only, date-aware
  report selection, trusted artifact hashes and matching snapshot/corpus versions.

- Start with `app/backend/ml/notebooks/default_training.ipynb` and `ml/default_training.py`.
  The notebook calls the shared offline training pipeline. It has no saved
  outputs. Install optional dependencies with `python -m pip install -e '.[ml]'`.
  See `ml/README.md` for Windows commands and required input files.
- Current execution choice: run training on the Windows laptop, then show the
  results in the existing Azure-hosted frontend. Use `ml.run_training` to
  download inputs/train/export locally. Follow
  `docs/LOCAL_TRAINING.md`. No Azure ML job is needed for this path.
- GitHub Releases are disallowed. The existing delivery path packages the
  reviewed Windows prediction JSON without a Blob upload; key-based private
  storage access is the current cloud integration direction. The user explicitly
  authorized committing the Windows prediction JSON at
  `app/backend/deploy/frontend_predictions.json`. This is the single exception to generated
  result exclusion. The package builder validates and automatically includes
  that file. The app discovers it with no Blob access or extra setting. Keep
  datasets, label downloads, metrics, model binaries and credentials excluded.
  Do not substitute predictions generated on another computer. The Windows
  user copies their existing local output, commits it, pushes and manually
  deploys the new main commit through the existing App Service workflow.
  Preserve research/year labels. Blob publishing remains an optional alternative.
- App Service reads a private result bundle when `PREDICTIONS_BLOB_URL` is set,
  using Azure Identity and a one-minute cache. Those model/map/country reads
  bypass SQL catalogs. Other persisted-data/report paths still use PostgreSQL.
  Do not confuse this narrow prediction adapter with the full storage migration.
- The user selected latest-data research estimates for all countries. The
  default `ml.run_training` now evaluates first, refits on all eligible historical
  label rows, then scores the full catalog independently of label availability.
  All countries appear; at least four recent features are needed for a numeric
  score. Unknown current default status remains an explicit conditional assumption.
- Downloaded history starts in 1960 by default. Use the last complete year as
  feature reference, with the existing two-year lag to outcome year. Carry each
  feature forward at most two years, identically in evaluation and inference;
  record actual source years. No future backfill or silent all-median scores.
- Latest result bundles use schema 2, distinguish insufficient data, and mark
  countries outside labeled training coverage. Schema-1 historical results stay
  compatible. Preserve the user's committed Windows bundle until they rerun and
  push it; Mac verification outputs stay outside Git.
- Risk colors use fixed green <10%, yellow 10–<50%, red ≥50% model-estimate
  bands, with gray for insufficient data. Do not label these bands guaranteed
  safety or certain default. GDP growth keeps a separate palette.
- The current research target is **sovereign default onset** in outcome year Y:
  conventional debt in default becomes positive after an explicit zero stock
  in Y-1, using the 2026 BoC–BoE workbook. Ongoing defaults, unknown prior status
  and negative stocks are excluded. This target has country-level scope.
  Loan repayment and rating downgrades require their own outcomes and labels.
- Inputs are immutable WDI snapshots and the official label workbook. The
  nine-feature schema is `backend.ingestion.indicators.GLOBAL_INDICATORS`. Total GDP is
  a tenth display indicator outside that research schema. Retain nulls and
  require at least four observed research features per eligible row.
- The research model uses Y-2 annual features for an end-of-Y-1 forecast of Y. This is
  an assumed publication lag. Revised WDI history does not establish what was
  known at the historical prediction date. Resolve that limitation before
  interpreting backtest probabilities as live lending forecasts.
- Train through 2013, select model and classification threshold on 2014–2018,
  and evaluate on 2019–2025. Training needs longer history than the frontend's
  2015–2025 display window. Keep model/threshold selection outside the test set.
- Existing candidates are an event-rate baseline, median-imputed/scaled logistic
  regression and histogram gradient boosting. Compare PR performance, ROC-AUC,
  Brier score and confusion matrices. Preserve saved-run provenance and report
  rare-event coverage and false positives. Local historical test predictions
  and research artifacts are excluded from Git.
- Next ML work: validate label semantics/coverage, feature units and historical
  availability; add walk-forward evaluation and calibration/reliability checks;
  examine country/period coverage and missingness; version schemas, dependencies,
  data hashes and artifacts. Repeated experiments must not turn the historical
  test period into another tuning set. Production approval is a separate step.
- Intended delivery: Azure ML runs offline training/evaluation with versioned
  Blob datasets on Azure-managed compute. Export trusted reviewed artifacts to
  Blob, record model references and versioned country predictions in Cosmos DB,
  and let App Service load an appropriate artifact for lightweight inference.
  Do not train during API requests. An optional AML job definition exists, but
  local training is the current execution choice. No production scorer is wired.
- RAG is a later, separate evidence branch: official PDFs in Blob, page chunks
  and metadata in Cosmos DB, country-scoped retrieval, then Azure OpenAI using
  passages plus the actual model result/availability and dated structured data.
  Report evidence provides context. Claimed model drivers need validated
  attributions from the model itself. Keep the public card Coming soon.

## Azure and Windows direction

- The user has an App Service, Blob Storage and Cosmos DB already. Discover
  their actual names, endpoints and Cosmos API using available read-only metadata.
  Target Blob for PDFs/datasets/models and Cosmos for metadata/chunks/predictions.
  Read `docs/AZURE_HANDOFF.md` for the implementation plan.
- The user confirmed Azure data access uses **access keys/connection strings and
  private endpoints**, with no data-plane role assignments. This supersedes older
  managed-identity/RBAC plans. Reuse keys supplied through ignored local settings
  or server-side app settings; never print them or request them in chat. Verify
  private DNS and connectivity from Windows and the future hosted runtime. Azure
  CLI management discovery is optional where permitted, not data authentication.
  Do not require/assign roles or change the existing GitHub deployment identity.
- Confirmed account mapping: `sovernriskai` is the data lake;
  `sovernriskaiv1` is Blob storage. Use `sovernriskaiv1` for the hosted
  prediction JSON with its configured key and private network path. Verify Azure ML
  datastore bindings independently before cloud training.
- SQLAlchemy/PostgreSQL, local PDF archives and SQL-backed health/report paths
  still exist in the code. The Blob/Cosmos migration is planned, not implemented.
  Changing connection strings alone does not perform that migration. Preserve
  latest-vintage, explicit-null, retry and failed-refresh behavior while porting.
- Develop in Windows VS Code with PowerShell, native Python/Node, the existing
  Azure CLI identity and GitHub SSH. Use Azure services for the cloud runtime.
  Do not introduce Docker, database emulators or PostgreSQL Flexible Server.
  Azure ML and Azure OpenAI are planned services; discover existing resources
  before proposing additions. OCR is optional if scanned PDFs require it.
- Use the configured service keys/connection strings for Blob/Cosmos and API keys
  for optional AI services over their private network paths. Inspect client code:
  the existing prediction Blob adapter uses Azure Identity and needs an explicit
  key-authentication change before it supports this setup. Do not claim adding a
  key setting alone changes that adapter. Keep credentials server-side and out
  of Git, notebooks, logs and frontend bundles. Reuse SDK clients. Blob/Cosmos
  writes need explicit version completion and recovery, since they span stores.

## Working and delivery rules

- Preserve the modular monorepo, readable functions and existing user work.
  Run Python modules from the repository root. Align API schemas and frontend
  contracts. Preserve dates, provider revisions, source URLs, hashes and nulls.
- Create a feature branch, verify locally, push that branch and inspect CI.
  Merge main only when the user requests it. A main merge does not authorize
  Azure publishing. Both App Service deployment workflows require an explicit
  manual dispatch from main. Keep push/PR workflows limited to checks and
  packaging. Never dispatch deployment as part of source delivery.
- Do not provision/scale Azure resources or start cloud ML jobs without an
  explicit instruction. Source delivery does not authorize those actions.
  Keep ML dependencies and artifacts outside the App Service package.
- Run meaningful tests for the changed behavior. ML checks run with
  `python -m pytest -q ml/tests` after installing `.[dev,ml]`. Synthetic test
  inputs must be isolated. Existing backend CI still uses PostgreSQL until the
  storage migration; report exactly which runtime was verified.
- Update PROJECT_STATE, DECISIONS and the model card when scope/status changes.
  Distinguish completed research, planned services and validated live behavior.
