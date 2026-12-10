# Use Case 1 · Runnable local research demo

Updated December 1, 2026. The local demo implements the map → country → shock →
comparison → summary → JSON export flow. It also includes a separate numerical
+ report-text prediction model. These remain conditional research estimates;
production calibration, causal shock transmission and Azure storage are not complete.

## Local result and scope

- Minimal frontend: map, three shock controls, baseline/stressed/delta, expandable
  indicator profile, and a summary containing the second model plus report citations.
- Country selection on the map and India/Kenya/Pakistan shortcuts. Changing country
  clears the previous scenario result. Selecting new shocks requires another run.
- Profiles show all nine actual inputs, source years and each country's reported
  ten-year range. Missing and carried-forward inputs remain visible. Historical
  range warnings are extrapolation diagnostics, not calibrated plausibility bounds.
- Fixed growth −2pp, inflation +3pp and debt-service/exports +5pp presets. These
  remain illustrative assumptions. Other features stay fixed; no automatic
  commodity, interest-rate or exchange-rate transmission is invented.
- Deterministic explanation plus country-scoped, page-cited report passages. This
  text explains context; it is separate from both numerical prediction models.
- Local audit records and JSON exports preserve input/output/model provenance.
- All local scenario paths work without a SQL connection, Azure or an LLM service.

The existing Windows bundle under `app/backend/deploy/` is unchanged. A separate ignored local
run uses the existing real 1990–2025 WDI snapshot and BoC–BoE workbook. Its refit
uses 1,510 eligible rows across 101 issuers, and scores 194 of 217 catalog economies.
Reference year 2025 maps to outcome year 2027 under the existing two-year lag.
These are local-run counts, not claims about the Windows artifact.

## Second model: numerical inputs plus report text

`ml.text_enhanced` trains a separate logistic model on numerical inputs and TF-IDF
features from official country-report text. The text corpus is sourced from the
World Bank Documents & Reports API, with separate document and disclosure dates.
Regional documents and unknown availability dates are excluded. Historical text
must be available by the end of the year preceding the outcome. Publication is
at most two calendar years old and disclosure at most one calendar year old at
that cutoff. Late disclosure does not make an ancient report fresh. Vocabulary and preprocessing are fitted on
the training split only, not on validation/test documents.

The first complete expanded corpus contains 1,180 readable country reports.
Matching to eligible labeled WDI rows produces 334 country-year examples across
70 issuers, including 32 default onsets. Report counts are not independent labeled
training counts. The chronological experiment has:

| Split | Outcome years | Rows | Default onsets |
| --- | --- | ---: | ---: |
| Training | 2006–2018 | 145 | 14 |
| Validation | 2019–2021 | 40 | 7 |
| Test | 2022–2025 | 149 | 11 |

On that experiment, numerical-only logistic regression's test Brier score is
0.07215; numerical + text is 0.07278 (lower is better). Text therefore **has not
demonstrated improved probability accuracy**. The model is shown as experimental,
with its own dates, source report and limitations. It is not an adjustment to the
primary gradient-boosting score: model family and eligible training cohort differ.

After preserving this comparison, the text model is refitted on all 334 eligible
historical examples for the local research demo. Earlier test metrics do not
independently validate that refit. It holds report text fixed while applying the
selected numerical shocks. Missing recent country text returns an unavailable
second estimate rather than an all-median score or a made-up number.

Current disclosure metadata does not prove original historical text bytes have
never been corrected. Revised WDI history, limited default events, report-selection
bias, unverified current default status and missing calibration remain limitations.
The experiment is exploratory, not a production probability model.

## Start the prepared checkout on this Mac

From the repository root:

```sh
app/backend/.venv/bin/python -m app.backend.scripts.run_local_simulator
```

Open [the simulator](http://127.0.0.1:8000/simulator?country=IND) or the root URL.
When a scenario model is configured, the root shows the same minimal simulator.
The local map and profile use the frozen model inputs; they do not require a live
World Bank fetch. The original app's live-data routes and SQL-backed health check
retain their existing behavior. Local model status is checked separately.

The launcher reuses `app/backend/ml/artifacts/local-simulator/local-run.json` and optional
`text-run.json`, which pin trusted model hashes and matching dataset/corpus files.
It sets process-local configuration, never overwrites `.env` or the tracked
Windows JSON, and binds only to `127.0.0.1`. Ctrl+C stops it. Restart after model,
corpus or frontend build changes.

## Prepare a fresh checkout in VS Code

Open the repository root in VS Code. Use PowerShell on Windows and install Git,
Python 3.13, and Node 22.12+ or 24 LTS. Preserve existing changes and pull the
appropriate branch from `Kuppudi/sovernrisk`, then run:

```powershell
npm --prefix app run setup
npm --prefix app run prepare
npm --prefix app run train
npm --prefix app start
```

Setup creates/reuses `app/backend/.venv`, installs dependencies, builds the frontend,
and preserves/migrates previous local files. Preparation downloads the numerical
inputs and BoC-BoE labels to `app/backend/data/raw/local-simulator/`, citation PDFs/index
to `app/backend/data/scenario-evidence/`, and historical report corpus to
`app/backend/data/scenario-corpus/reports.json`. A corpus is the dated collection of report
text used to train the second model; the recent citation PDFs are separate context.

Training evaluates/refits both models under `app/backend/ml/artifacts/local-simulator/`, writes
`local-run.json` and `text-run.json`, then exits. It does not overwrite
`app/backend/deploy/frontend_predictions.json`. The launcher can reuse an existing matching
snapshot configured in the run manifest. Startup builds and serves the prepared
app without downloading data or retraining. Open
<http://127.0.0.1:8000/simulator?country=IND> and leave its terminal running.

For later runs use `npm --prefix app start`, or `npm --prefix app run dev` for Vite/API source reload.
Use `npm --prefix app start -- --port 8001` when needed. `npm --prefix app run check` runs automated checks;
`npm --prefix app run package` prepares a manual-release ZIP without deploying. Neither local
flow requires Azure, SQL, Docker or a hosted language model.

For explicit custom training paths:

```powershell
npm --prefix app run train -- --snapshot "app/backend/data/raw/local-simulator/wdi-snapshot.json" --default-workbook "app/backend/data/raw/local-simulator/BoC-BoE-Database-2026.xlsx" --output "app/backend/ml/artifacts/local-simulator"
```

Raw inputs and model files are local, ignored artifacts; `git pull` transfers code,
not another computer's data/models. Setup recognizes this checkout's older saved
paths; it does not infer foreign machine paths or overwrite conflicting datasets.
See [the complete layout/migration guide](../DEVELOPMENT.md) and
[Copilot's execution runbook](../../.github/COPILOT_LOCAL_SETUP.md).

## API and audit behavior

- `GET /api/scenarios/status`: readiness and research-run metadata.
- `GET /api/scenarios/countries` and `/countries/{iso3}`: frozen catalog/profile.
- `GET /api/scenarios/map`: baseline risk or GDP growth using the same frozen run.
- `GET /api/scenarios/presets`: supported input perturbations.
- `POST /api/scenarios`: calculate both models, retrieve context and save the result.
- `GET /api/scenarios/history?country=IND`: up to 20 recent complete local records.
- `GET /api/scenarios/runs/{run_id}` and `/export`: retrieve/export a saved result.

Results are atomically published under ignored `app/backend/data/scenario-runs/`. A missing
optional text model or evidence index does not fabricate results or replace the
primary calculation. Invalid core model provenance or baseline mismatch blocks
the calculation. Both ingestion-style manifest hashes and the existing downloader's
observation hashes are validated; a full manifest hash is recorded for either.

Current confidence intervals, calibrated country-specific shock limits, historical
model selection, extra fiscal/debt-structure predictors, Azure persistence and
Foundry-generated prose remain outside the completed local flow. These require
separate evidence and validation rather than UI placeholders presented as finished.

## Verification on December 1

Backend: 121 checks passed, one optional check skipped. ML/scenario and report
tests passed separately; frontend tests and the production build passed. Twelve
real-data local HTTP flows covered all three presets individually and combined
for IND/KEN/PAK, with both models, country citations and byte-equivalent saved JSON
exports. Browser checks covered country changes clearing results, combined shocks,
all three demo countries and an actual downloaded JSON file. Verification records
remain local under `app/backend/data/scenario-verification/`; they do not establish predictive
accuracy, causal validity or production probability calibration.
