# Project status and decisions

## Current application

- VEGA serves a World Bank country map, a relative debt-pressure score, a government debt chart, and a country research chat. The October 2026 MPO export contains 149 economies, with enough inputs to score 142. The chart shows reported historical values and the published World Bank outlook.
- The [VEGA notebooks](../app/vega/README.md) prepare the data, calculate scores and peer groups, test experimental forecasts, and export the dashboard snapshot.
- The research chat uses the published figures and available report excerpts. Azure OpenAI can generate cited answers when configured. Cosmos DB vector retrieval for VEGA is planned.
- The [Invoice Assistant](invoice-assistant/architecture.md) shares the FastAPI server and React build. Its Azure configuration is covered in the [deployment guide](DEPLOYMENT.md).
- The previous default-risk and policy-shock models remain available as local research tools. The [model card](MODEL_CARD.md) describes their limitations.
- The [RFP Response Assistant](use-cases/rfp-response-assistant.md) is a proposed workflow for PDF analysis, cited questions and answers, and proposal drafting. The use-case document records scope and acceptance criteria.

## Architecture decision history

These entries record earlier decisions in their original project context. See the [development guide](DEVELOPMENT.md) for current paths and commands.

### ## 2026-12-02 · Blob/Cosmos-only runtime migration through Windows Copilot

The user rejected PostgreSQL for the app and selected updating the Copilot runbook
for implementation on Windows. Blob/ADLS stores versioned files; Cosmos DB stores
queryable application data/metadata and run indexes. Existing keys/private endpoints
remain the access method. Replace active SQL sessions/routes/health/ingestion,
report/scenario persistence, runtime dependencies, fixtures and CI rather than only
changing connection strings. Preserve offline training and the explicit local demo.
Do not introduce SQLite or a silent SQL fallback. Verify existing container schemas
and ownership, preserve old resources/data, and separate live write scope and manual
deployment from repository changes. The updated runbooks are implementation
instructions; this documentation change does not claim the migration is complete.

### 2026-12-02 · Explicit cleanup for Windows local leftovers

Git delivery moves tracked source but leaves ignored/untracked environments,
caches and datasets on existing computers. Provide `npm run clean` independently
of dependency installation/training. Guard active root `.venv`/`.deployvenv` before
moves, preserve exports separately, and relocate root SQLite databases with URL
compatibility. Merge only disjoint or byte-identical data; archive duplicate
originals and repeated archive destinations without overwriting. Differing data
and database WAL/journal sidecars require reconciliation, not deletion. Preserve
unknown folders for review. This does not activate Azure or change model semantics.

### 2026-12-01 · Clean layout and root npm commands

Active source is grouped under frontend/backend/.github/docs/app/ml. Ingestion
moved into backend, orchestration and local data into app, and tested notebooks
into ml. Inactive pages, placeholders and old local tooling are preserved under
`test_junk`, excluded from imports/builds/releases. Necessary root manifests remain.
Use `npm run setup`, `npm run prepare`, `npm run train`, then `npm start`;
`npm run dev` supports live reload. Existing data/model/bundle bytes are preserved,
with path-manifest backups and explicit migration-conflict errors. Model semantics,
reviewed deployment predictions and manual Azure release boundaries are unchanged.
See `docs/REPOSITORY_LAYOUT.md` for the movement inventory and commands.

### 2026-12-01 · Select the three-agent RFP Response Assistant

The user chose the RFP assistant after discussing World Bank and Cognizant-style
workflows. Define one workspace with PDF analysis, evidence-backed RAG discussion,
and response writing. The proposed MVP produces an editable proposal, a
requirements-response matrix, and clarification questions from one RFP and a
selected reference library. See `use-cases/rfp-response-assistant.md`.

Keep requirements separate from evidence of supplier capabilities, preserve
page-level references, and label missing information. Use distinct agent roles
with shared structured evidence; separate model training is unnecessary. This
records product direction, not completed implementation, cloud activation, or
authorization to submit proposals. Preserve the existing sovereign-risk app.

### 2026-12-01 · Key-based Azure access over private endpoints

The user clarified that Azure services are accessed with access keys/connection
strings and private endpoints, without data-plane role assignments. This replaces
earlier managed-identity/RBAC proposals for data access. Keep existing GitHub
deployment authentication separate. Reuse ignored local/server-side credential
settings, report only names/presence, and verify private DNS/routing from each
runtime. Do not ask for keys in chat or change public access as a workaround.

The Copilot runbook performs local setup and then read-only Azure assessment.
It must distinguish key availability, client support and network reachability.
The existing prediction Blob client uses `DefaultAzureCredential` and needs an
explicit key-auth change; storage/scenario adapter work and hosted packaging are
still gaps. This documentation change does not implement or deploy those adapters.

### 2026-12-01 · Local demo with separate numerical and text-enhanced models

Keep the frontend minimal: map, simulator controls, indicators in expandable
details, and a short summary. Use the configured frozen snapshot for the local
map/profile, keeping source years and model baseline consistent and allowing an
offline local flow. Additional country-specific fiscal/debt-structure predictors
remain explicitly unmodeled rather than being inserted into an untrained schema.
Country historical ranges are diagnostics, not calibrated plausibility rules.

Prepare a separate local research run from existing real files to make the app
runnable without the missing Windows artifact. Preserve the user's Windows JSON
and previous model outputs. Keep models, corpora and PDFs ignored; pin trusted model
hashes and validate both existing snapshot-hash formats. Serve only on loopback,
configure process-local settings and keep deployment manual.

The text-enhanced model is an actual supervised numerical + TF-IDF logistic model,
separate from extractive report context and from Foundry generation. Evaluate it
against numerical-only logistic regression on the same report-covered cohort.
Respect publication and disclosure cutoffs and reject stale publication text even
when disclosed recently. Keep vocabulary fitting inside the training split. Record
small event counts, selection/revision limits, and measured lack of improvement;
never present the second score as a calibrated production estimate or a causal
explanation of the primary model. The full-history refit has separate provenance.

Persist complete local audit records atomically and export the actual stored inputs,
results and citations. A missing optional text artifact/report corpus remains an
explicit unavailable result; the primary model still requires baseline reproduction.

### 2026-11-24 · Local Use Case 1 before Azure integration

Build one-country conditional scenario inference locally, with India and two
World Bank-researched demo examples (Kenya and Pakistan recommended). The user
will provide the matching Windows model/snapshot later. Do not replace their
committed bundle or train a substitute model. Keep model/snapshot paths and the
reviewed model hash in operator configuration, never HTTP request bodies.

Use the same frozen model and hashed snapshot for baseline and stress. Require
baseline reproduction and matching source years; preserve the two-year outcome
lag and bounded carry-forward policy. Fixed presets directly modify growth,
inflation and debt-service/exports, with provisional magnitudes awaiting agreement.
Preserve flat/decreasing model responses and disclose held-fixed inputs, unverified
default status, calibration limits and missing uncertainty intervals. No causal
claims or automatic shock transmission mappings are introduced.

Lazy-load optional ML dependencies. Local scenario endpoints are independent of
SQL/cloud; the hosted release still excludes ML artifacts/runtime. Cache only
validated immutable inputs and require process restart after file replacement.
Azure storage, UI/export and cited narrative are subsequent work. The user is
considering deterministic text versus Foundry after requesting an explanation of
those options. No cloud writes, deployment or resource changes are part of this work.

### 2026-11-18 · Latest-data inference beyond the held-out label cohort

The user requested all-country research estimates and selected latest data.
Separate evaluation from full-history refitting and inference. Score the catalog
using the selected learner even when a country has no historical labels, with
explicit training-coverage metadata and conditional event semantics. Preserve
the four-feature minimum and unavailable results for insufficient inputs.
Use the same maximum two-year forward carry in evaluation and inference, retain
actual source years, and never fill from future observations. Default extraction
starts in 1960. Revised-history and calibration limitations remain explicit.

Keep schema-1 historical results compatible and use schema 2 for full-catalog
latest results. A 2026 as-of date targets 2027 using 2025 reference features.
The existing Windows data file remains unchanged until the user regenerates it.
Display green below 10%, yellow from 10% to below 50%, red at least 50%, and gray
when unsupported. Labels describe model estimates, not guaranteed default/safety.

### 2026-11-18 · Commit the user's Windows prediction JSON

The user cannot use GitHub Releases and explicitly requested putting the local
prediction JSON in the repository. Allow exactly
`app/deploy/frontend_predictions.json` as the reviewed generated-result exception.
Use the Windows-generated file; do not substitute a different machine's output.
Automatically validate and package this path, while retaining the explicit
`--predictions-file` override for local packaging. Keep other generated data,
labels, weights and credentials excluded.

Remove the Release-tag input and asset download from the manual App Service
workflow. The user's source push runs CI; manual deployment then uses the
existing deployment identity. File discovery and validation apply equally to
both App Service package workflows. Invalid JSON fails packaging before release.

### 2026-11-18 · Prediction file in the App Service release

The user lacks Blob Contributor access and already has an App Service release
path. Support including a validated research result JSON in the deployment ZIP.
The file is discovered automatically and takes precedence over Blob settings;
an explicit `PREDICTIONS_FILE` override has highest priority. Invalid configured
files fail clearly rather than silently switching to old results or a new store.

Keep packaging opt-in through `--predictions-file`. Normal GitHub source builds
cannot include ignored outputs on the laptop. Deploy the locally built ZIP using
the existing authorized release channel. This requires App Service deployment
access and grants no new storage permissions. Preserve research/year labels,
exclude model binaries/raw data, and retain Blob as an optional alternative.

For the user's existing GitHub deployment channel, accept a reviewed result JSON
as a Release asset selected by an explicit tag input on the manual workflow.
Download only `frontend_predictions.json` from this repository and validate it
before packaging. Use the workflow's existing deployment identity. Keep release
creation, data upload and workflow dispatch as explicit user actions; no Azure
role assignment to the laptop identity is required by this path.

### 2026-11-17 · Local training, Blob result delivery

The user selected Windows laptop training and the existing Azure-hosted frontend.
Run the experiment locally and export a versioned JSON bundle. A separate,
explicit command uploads results to the existing Blob account. App Service reads
the bundle using managed identity when `PREDICTIONS_BLOB_URL` is set. Avoid an AML
job and private PostgreSQL access for this training/result-delivery path.

Keep model binaries on the training side. The API validates JSON probabilities,
country coverage, duplicate rows and provenance. Upload an archived complete
bundle before replacing the current result blob. Cache reads for one minute.
This is a prediction-only Blob adapter; existing SQL storage remains elsewhere.

The current experiment supplies historical held-out probabilities. Keep the
Historical research label, outcome year, feature lag and model limitations.
Do not relabel imported backtest rows as live validated forecasts. Current
prediction delivery requires another explicit forecasting/validation phase.
Azure publishing/configuration remains a manual action, separate from source work.

### 2026-11-17 · ML handoff, Blob/Cosmos and source-only delivery

The latest user direction uses the existing App Service, Blob Storage and
Cosmos DB. This supersedes the previous PostgreSQL storage target. Port the
current SQL and local-file paths deliberately; the target migration has not
been implemented. Use native Windows Python/Node, Azure CLI and GitHub SSH.
Docker is outside this implementation. Azure resource changes and deployment
are deferred to a later explicit instruction.

The user authorized pushing the ML starter, its tests, the Azure handoff and
Copilot instructions, then explicitly requested the main merge. Azure publishing
remains stopped. Remove the generated workflow's main-push deployment trigger
and guard its deploy job to manual dispatch from main, matching the existing
App Service workflow. Source delivery and main merges must not deploy Azure.

The initial ML target is country-level conventional sovereign default onset,
conditioned on explicit prior-year zero default stocks in the BoC–BoE workbook.
Keep nine WDI research features and chronological model/threshold selection.
The two-year lag is an assumption with revised historical data; it is not proof
of historical availability. Keep production scores unavailable while research
validation and inference integration remain incomplete.

Plan Azure ML offline jobs with Blob datasets/artifacts, Cosmos model/prediction
metadata, and App Service inference. A later Azure OpenAI RAG branch will combine
country-scoped PDF passages and real model context with page citations. Keep
the public AI / RAG card Coming soon during this work.

### 2026-11-17 · API frontend and country report RAG

The user subsequently simplified the public dashboard. Show country fundamentals
inline, and present AI / RAG as a Coming soon card. Comparison, country reports
and data explorer controls do not appear in the user interface. Keep the PDF
and retrieval services as groundwork for the later AI card.

The later map refinement adds a right-hand default-risk/GDP-growth toggle,
native SVG zoom and panning, map-based country selection, and a key-indicator
dropdown on the compact history chart. Default risk starts with unavailable
values until a validated model supplies scores. A metric switch preserves zoom.

The user chose API-backed World Bank frontend data with short server caching,
retaining versioned structured snapshots for model training. Reuse official WDI
CSV download parsing because the JSON observations endpoint timed out during
verification. Cache ten validated indicator responses in worker memory for five
minutes. Preserve missing values, revision dates and content hashes.

The user requested current country debt PDFs and chose Azure OpenAI for generated
explanations. Persist official report metadata and page-preserving chunks in
PostgreSQL, archive original PDFs by hash, and retrieve with country-scoped BM25.
The first implementation searches World Bank publications and joint DSAs that
appear in its catalog. Store document dates separately from indexing dates.
Generated answers use retrieved evidence and explicit model availability. Model
prediction drivers require validated feature attributions.

Keep Azure generation settings server-side and make cited passage search usable
before credentials are configured. Scanned PDFs report that OCR is required.
Report refreshes commit new chunks atomically and preserve an existing index on
failure. No Azure resources are provisioned by the implementation.

### 2026-11-10 · World Bank data engineering notebook

After approving a section-by-section plan, the user authorized a World Bank-only `ml/notebooks/data_extract.ipynb` for learning data engineering before ML and RAG. Keep readable Python/pandas logic visible in cells and reuse the existing official connector, validators, hashing, and transactional storage. Notebook extras are development dependencies, not App Service dependencies; backend CI installs them to exercise the notebook tests.

Default execution writes versioned raw/Bronze, cleaned/Silver, and country-year/Gold files without reading a database URL. A scope-specific checkpoint advances only after successful publication. Overlapping refreshes replace recent values, including explicit null revisions; preserve earlier immutable versions and archive lineage. Incremental history combines retrieval vintages and does not establish knowledge at the historical prediction date.

Optional PostgreSQL loading requires an environment URL, a credential-free destination preview, and a separate disabled-by-default load switch. Load already-extracted data with existing run audits and atomic/idempotent storage. It neither re-downloads the API nor provisions resources. Azure ML execution and access from its compute to private PostgreSQL require separate user setup and remain unverified.

### 2026-11-10 · ADB SDMX data

Use KIDB's official country and indicator catalogs and SDMX CSV endpoint. Map legacy provider economy codes to ISO3; reject unsupported countries and subnational areas. Preserve source columns and footnotes, normalize documented USD multipliers to millions, reject duplicates/changed units/forecast statuses, and leave absent years as gaps. Pace every request and retry at least 3.1 seconds apart for the documented 20/minute limit. Reuse the audited additional-source pipeline; no schema change is needed.

The initial series are total international reserves, long-term principal repayments, and long-term interest payments. Two debt descriptions are missing upstream; disclose missing metadata instead of inventing it. ADB republishes other organizations' data and has varying country coverage/reference periods. Keep provenance and avoid treating duplicate measurements as independent predictors. The user is learning data engineering and Azure, not deploying a validated credit model.

### 2026-11-10 · Additional official data sources

Keep separate provider parsers and share only HTTP retries, storage, and run auditing. Register country metadata through the existing World Bank importer first. Namespace IMF codes by provider and dataset so different series cannot overwrite one another. No schema change is required. The UI reads source names and units from the API rather than assuming every value is World Bank data or a percentage.

IMF DataMapper v2 provides four initial fiscal series from WEO and Fiscal Monitor. Import only completed years before the provider's projection cutoff; fail if that cutoff is unknown. Earlier values can still be estimates. Preserve release metadata and unknown publication dates. Unlike WDI's rectangular response contract, IMF can omit unavailable years; keep those as gaps and require some numeric data for each requested country. The application remains a learning project with untrained models, not a point-in-time default model.

The user now manually deploys the built ZIP with Azure Quick Deploy. GitHub's deployment job can remain skipped; the artifact-build job is sufficient. New provider imports remain explicit commands, not web-startup tasks or scheduled Azure jobs.

### 2026-11-03 · Modular monorepo

Use the supplied repository root as the platform root. `backend/app` owns API/configuration/persistence; `ingestion` owns source connectors/validation/jobs; `frontend` owns the UI; `ml` is reserved for offline model work. No microservices or redundant wrapper directory. Synchronous SQLAlchemy sessions keep transactions straightforward; HTTPX handles asynchronous source I/O in the ingestion command. API queries run in FastAPI worker threads.

### 2026-11-03 · PostgreSQL persistence

Use PostgreSQL 17 through Compose, psycopg 3, SQLAlchemy 2, and explicit Alembic migrations. SQLite is the fast isolated test fallback. Startup never calls `create_all`. Database errors do not disclose URLs or credentials.

### 2026-11-03 · Snapshot and provenance design

Add `data_snapshots` to the requested schema with a SHA-256 content ID and raw-response path. Observation uniqueness includes this version to retain revisions. Each ingestion run has a durable independent audit record; country/indicator/snapshot/observation writes commit atomically. Identical snapshots reuse observations. Latest selection uses the last successful check time, so source reversions work without mutating retrieval timestamps. Original definitions and country metadata are recoverable from the archived normalized manifest. Backups must preserve archives and database rows together.

January 1 encodes an annual period, not an actual release date. WDI `lastupdated` is only a provider revision date; individual publication dates remain null. Retrieval vintages provide reproducibility, not proof of historical availability. Require an explicit value or null for each requested series/year; partial provider results fail the job. Only a single ingestion writer is supported; distributed locking and abandoned-run recovery are deferred.

### 2026-11-03 · Truthful modeling boundary

Both models are unavailable. No authorized ratings dataset, supervised target definition, historical-vintage evidence, calibrated model, or approved artifact is supplied. Reserved database rows alone cannot enable inference. Future serving must validate artifacts, feature schemas, metrics, calibration, target definition, and licensing. No arbitrary weighted score is exposed as a credit rating.

### 2026-11-03 · Frontend and reports

Vite proxies API calls locally; production uses an explicit API origin. TanStack Query owns server state; Recharts visualizes observations without connecting missing values. Deterministic Python reports disclose missing series and differing years. Browser print/save-to-PDF avoids a heavy PDF runtime in App Service B1. Full reporting and accessibility QA remain later milestones.

### 2026-11-03 · Deployment deferred

Prepare CI, environment examples, and Azure notes. Cloud resources and deployment remain deferred; source delivery follows the authorized feature-branch workflow below. Target Static Web Apps + Linux App Service B1 + PostgreSQL Flexible Server + Blob Storage. ML dependencies stay optional and outside the serving process until required.

### 2026-11-03 · Map first, with plain code and labels

The user's preferred entry point is an understandable world map, modeled on the World Bank data experience. Use a locally bundled Natural Earth SVG map with D3 geographic projection, rather than a paid map service or tile infrastructure. Keep indicator/year/country controls, exact-year values, a numeric color legend, and a short selected-country trend. The map palette describes indicator magnitude, never unvalidated sovereign risk. Other countries remain gray until real data is imported. Existing comparison, reports, and tables stay accessible from a simpler top navigation.

Add a single map-data API request instead of making a request for every country. The endpoint reuses latest-vintage selection and explicitly rejects unknown indicators/invalid years. Geography is independent of economic coverage and does not supply substitute data. Country selection includes imported countries even when they are absent from the coarse map outline.

Favor descriptive names, direct loops, and functions with one task. Split download/validation and snapshot storage from the ingestion orchestrator; move report and CSV formatting into their own service modules. Keep useful comments about atomicity, missing values, and dates. Provide a short code-reading guide instead of introducing new abstraction layers or frameworks.

### 2026-11-03 · Minimal ML-first homepage and sequential delivery

The user clarified that the main purpose is sovereign lending/repayment-risk analysis for development-finance institutions, other lenders, and insurers. Use the app name SovereignRisk AI and main headline Sovereign Credit Risk. Remove marketing copy and instructional paragraphs from the first page. Default to ML risk assessment, with a separate Indicators view. An economic growth or inflation value must never color a risk map or populate the risk score card. Until validated models exist, show a dash and a concise Not trained/Unavailable state. Keep detailed limitations in an expandable section; do not relabel downgrade probability as repayment probability.

The user authorized GitHub delivery feature by feature: frontend first, then backend foundation, then backend/ingestion/integration. Each feature gets its own branch, local validation, push, CI verification, and main merge before the next starts. Do not publish all local work as one oversized change. Paid Azure provisioning remains unauthorized.

### 2026-11-10 · One App Service for React and FastAPI

The user authorized converting the code so the whole application runs in one Azure App Service. This supersedes the earlier Static Web Apps frontend architecture. PostgreSQL remains a separate database service; no paid resources are provisioned by the conversion.

Build React once with Vite, then serve its output from FastAPI. Register API routes first. Explicitly register the known React page URLs so saved links and browser refreshes return index.html, while unknown API paths, unknown pages, and missing assets retain real 404 responses. The frontend uses relative requests and CSV URLs; it needs no external API origin. Keep the optional Vite development server for local editing only.

Use a short startup script and an allowlisted ZIP packager. The ZIP includes source, migrations, requirements, and the compiled frontend, excluding credentials, local datasets, dependencies, and Git metadata. Fail packaging if the frontend is incomplete. CI also extracts a real package and verifies the HTML, assets, deep links, and API in a fresh Python process.

Replace the generated Static Web Apps workflow with an App Service build/package workflow. Pushes validate and upload an artifact only. An explicit manual run from main can deploy to an existing App Service using GitHub environment-scoped OIDC. The user controls resource setup, database configuration, and that deployment action. Migrations and ingestion stay separate from web-process startup.

The next ML feature should use `.ipynb` training notebooks for Azure Machine Learning. App Service will load exported validated model artifacts. RAG remains a later feature after model training and evaluation.
