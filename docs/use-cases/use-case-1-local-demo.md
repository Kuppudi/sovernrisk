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

The existing Windows bundle under `deploy/` is unchanged. A separate ignored local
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
.venv/bin/python -m scripts.run_local_simulator
```

Open [the simulator](http://127.0.0.1:8000/simulator?country=IND) or the root URL.
When a scenario model is configured, the root shows the same minimal simulator.
The local map and profile use the frozen model inputs; they do not require a live
World Bank fetch. The original app's live-data routes and SQL-backed health check
retain their existing behavior. Local model status is checked separately.

The launcher reuses `ml/artifacts/local-simulator/local-run.json` and optional
`text-run.json`, which pin trusted model hashes and matching dataset/corpus files.
It sets process-local configuration, never overwrites `.env` or the tracked
Windows JSON, and binds only to `127.0.0.1`. Ctrl+C stops it. Restart after model,
corpus or frontend build changes.

## Prepare a fresh checkout (Windows PowerShell)

Run every command below from the repository root in VS Code's **PowerShell**
terminal. Git contains the scripts, not the downloaded data or trained models.
Python 3.13 and a supported Node.js version (22.12+ or 24 LTS) must be installed.

### 1. Pull the latest main

Preserve any uncommitted work first. Check `git remote -v`: use the remote that
points to `Kuppudi/sovernrisk`, not the older `Kuppudi/sovernriskAI` repository.
The commands below assume that remote is `origin`:

```powershell
git status --short
git switch main
git pull --ff-only origin main
```

### 2. Install dependencies and build the frontend

Create `.venv` only if you do not already have the project's environment:

```powershell
if (!(Test-Path .venv)) { py -3.13 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.lock -e ".[dev,scenario]"
npm --prefix frontend ci
npm --prefix frontend run build
```

### 3. Prepare the numerical dataset and default-history labels

If you already have the exact WDI snapshot and official workbook from your Windows
training run, keep them and use their actual paths in step 6. Otherwise:

```powershell
.\.venv\Scripts\python.exe -m scripts.prepare_scenario_inputs --start-year 1990 --end-year 2025
```

This downloads World Bank numerical inputs and the official BoC–BoE workbook,
validates their formats and records hashes. It does not train a model. Expected files:

| File | Meaning |
| --- | --- |
| `data/raw/local-simulator/wdi-snapshot.json` | Country/year numerical indicators, source metadata and dataset version |
| `data/raw/local-simulator/BoC-BoE-Database-2026.xlsx` | Historical default records used to construct supervised labels |
| `data/raw/local-simulator/inputs.json` | File paths, date scope and integrity hashes |

The command reuses a complete matching pair. It does not overwrite a different
dataset or an incomplete existing pair; use a different `--output` directory if
you deliberately want another version. If reusing old files, a dashboard-only
2015–2025 snapshot cannot supply the historical training split.

### 4. Prepare current country reports for citations

This downloads the reviewed India, Kenya and Pakistan PDFs and extracts text with
PDF page numbers. It creates `data/scenario-evidence/index.json` and cached PDFs.

```powershell
.\.venv\Scripts\python.exe -m scripts.prepare_scenario_evidence --sources docs/use-cases/scenario-evidence-sources.json
```

### 5. Collect the historical report corpus for the second model

**Corpus** means a collection of documents used as a dataset. Here it is official
World Bank country reports stored as readable text with country, document date,
disclosure date, source URL and hash. The text-enhanced model learns word patterns
from this historical collection. The recent PDFs in step 4 instead supply the
summary's extractive page citations; they are not sufficient to train the model.

```powershell
.\.venv\Scripts\python.exe -m scripts.collect_scenario_corpus --start-year 1990 --query "macro poverty outlook" --query "economic update" --query "country economic memorandum" --query "economic monitor" --query "public expenditure review"
```

Expected file: `data/scenario-corpus/reports.json`. The collector shows progress,
reuses cached text and checkpoints. This is the most download-intensive step;
keep the terminal open until it prints the final saved-report count. Ordinary
scenario scoring makes no outbound requests. Counts can differ from the prepared
Mac corpus because the public catalog changes.

### 6. Train both models and start the app

Use the paths from step 3, or replace them with your existing verified files:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_local_simulator --train --train-text --snapshot "data/raw/local-simulator/wdi-snapshot.json" --default-workbook "data/raw/local-simulator/BoC-BoE-Database-2026.xlsx"
```

The command trains a separate local structured model, then the experimental
numerical + text model, writes configuration manifests and starts the API/frontend.
It does not replace the committed Windows prediction JSON. Outputs include:

| Folder/file | Meaning |
| --- | --- |
| `ml/artifacts/local-simulator/latest_research_model.joblib` | Fitted structured model |
| `ml/artifacts/local-simulator/text_enhanced_model.joblib` | Fitted numerical + report-text model |
| `ml/artifacts/local-simulator/metrics.json` and `text_metrics.json` | Evaluation and coverage results |
| `ml/artifacts/local-simulator/local-run.json` and `text-run.json` | Matching paths and trusted artifact hashes for subsequent starts |

Open [the local simulator](http://127.0.0.1:8000/simulator?country=IND), select a
country, choose a shock and click **Run scenario**. The summary should show both
models and dated country evidence. Keep the server terminal open; Ctrl+C stops it.

### 7. Start again later without downloading or training

```powershell
.\.venv\Scripts\python.exe -m scripts.run_local_simulator
```

Keep the data/corpus/model files at their configured paths. Retraining is needed
when changing inputs, corpus or model definitions—not on every application start.
These files live only on the computer where you prepared them; `git pull` does
not transfer this Mac's prepared models to Windows. Train on Windows using the
steps above rather than copying a manifest containing Mac filesystem paths.

On macOS/Linux replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`. The
scikit-learn version must match reused artifacts. Use `--port 8001` if port 8000
is occupied. If a download fails, resolve provider/network access before training;
do not replace missing data with fabricated values. If text training reports
insufficient outcome classes, retain that failure and inspect corpus/label coverage.
No Azure resources, Docker, database server or paid model service are required.

## API and audit behavior

- `GET /api/scenarios/status`: readiness and research-run metadata.
- `GET /api/scenarios/countries` and `/countries/{iso3}`: frozen catalog/profile.
- `GET /api/scenarios/map`: baseline risk or GDP growth using the same frozen run.
- `GET /api/scenarios/presets`: supported input perturbations.
- `POST /api/scenarios`: calculate both models, retrieve context and save the result.
- `GET /api/scenarios/history?country=IND`: up to 20 recent complete local records.
- `GET /api/scenarios/runs/{run_id}` and `/export`: retrieve/export a saved result.

Results are atomically published under ignored `data/scenario-runs/`. A missing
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
remain local under `data/scenario-verification/`; they do not establish predictive
accuracy, causal validity or production probability calibration.
