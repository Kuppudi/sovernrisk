# VEGA — MPO government debt outlook

**Question:** What does the World Bank's next-year outlook suggest this government's
debt will be, as a percentage of GDP, and how closely can a model reproduce that
outlook using earlier economic indicators?

If government debt is $60 billion and annual GDP is $100 billion, the ratio is
60%. It measures debt relative to the economy's size. It is not a probability of
missing payments. Government debt includes domestic and external government debt.

## Data

- [World Bank MPO dataset](https://data360.worldbank.org/en/dataset/WB_MPO)
- [Combined MPO CSV, including forecast editions](https://data360files.worldbank.org/data360-data/data/WB_MPO/WB_MPO.csv)
- [CSV data dictionary](https://data360files.worldbank.org/data360-data/data/WB_MPO/WB_MPO_DATADICT.csv)

The file contains six Spring/Annual Meetings editions from 2024–2026. Some
indicator history starts in 1980, and projections extend to 2028. Coverage varies
by country, indicator and edition. Earlier indicator rows are not automatically
additional forecast labels.

The source is about 1.14 GB. The data notebook streams it once and caches only
selected nonmissing economic observations. Later runs reuse that smaller cache.
The source URL, retrieval time, last-modified header and ETag are retained.

## Country risk assessment map

This workflow uses two notebooks with inline Python and scikit-learn as its only ML library.

1. Run Blocks 1 and 7 in `notebooks/wbg_data_gathering.ipynb` with the prepared data in Git. Block 7 makes one table for country risk from a single World Bank release. Run the intervening preparation blocks when rebuilding the source panel. Block 6 is a standalone country evidence example.
2. Run `notebooks/wbg_risk_assessment.ipynb` from top to bottom. It learns four peer groups from older country-years, compares experimental forecast errors on later years, and exports `app/frontend/public/vega/risk.json`. The export includes an equal-weight score based on where each country ranks on four debt-pressure measures.

From the repository root, run `npm --prefix app run serve` and open `http://127.0.0.1:8000/simulator?country=BRA`. The dashboard reads the exported snapshot.

Choose a country on the map to see its relative risk score and debt chart. The chart spans two prior years, the current-year World Bank estimate, and its next-year projection. The notebooks retain the peer groups and the experimental forecast. That forecast comparison uses revised historical figures from one release. A publication-date matched accuracy comparison with the World Bank remains open.

## Earlier forecast experiments

1. `notebooks/wbg_data_gathering.ipynb` — five code cells: collect MPO data, preserve
   editions, convert units, calculate ratios and yearly changes, show missingness.
2. `notebooks/wbg_ground_truth.ipynb` — four code cells: take next-year published
   debt ratios as reference labels and join earlier inputs from the same edition.
3. `notebooks/wbg_ml.ipynb` — five code cells: show training, compare baselines,
   display estimates and drivers, then refit on all eligible labels.

The notebooks contain section titles, inline code and visible outputs. There are
no custom helper functions inside the notebooks.

From the repository root, open a shell in `app/vega`.

```sh
cd app/vega
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m ipykernel install --prefix .venv --name vega --display-name "Python (VEGA)"
.venv/bin/python -m jupyterlab notebooks
```

The committed prepared MPO tables let you run the label and ML notebooks directly
without downloading the raw source. Run the data-gathering notebook to rebuild
them from the World Bank file. Large raw downloads and local model binaries are
excluded from Git.

Select Python (VEGA). Set `VEGA_OFFLINE=1` to require the existing download cache.

## Engineering and labels

The numeric source code for government debt is `GGDBTTOTL`; GDP is `NYGDPMKTP`.
The notebook uses a published debt/GDP ratio where supplied, otherwise computes
`100 * debt / GDP` using matching nominal currency, year and edition. Currency
multipliers are applied first. Missing labels remain missing.

Inputs cover earlier government debt, GDP growth, CPI inflation, the GDP deflator,
exports, imports, investment, consumption, current account, fiscal and primary
balances, revenue/grants, expenditure, interest payments and net FDI outflows.
Yearly changes are added within each country and edition. Extreme values are
retained; the ML notebook shows the largest disagreements.

For a 2026 edition, the label is its published 2027 debt outlook and inputs come
from its 2025 records, including changes from 2024. Both inputs and label come
from that edition. Earlier-year entries may include estimates. `OBS_STATUS=A`
means a normal-quality value; it does not mean an actual observed outcome.

MPO years preserve country reporting conventions. They are not all calendar
years. For example, India's 2027 record refers to FY2027/28; cross-country results
should retain the original country-period interpretation.

**The label is a published World Bank forecast, not the eventual outcome.** Model
errors measure agreement with the World Bank outlook. They do not validate
real-world future accuracy or estimate default probability.

## Training

The model is simple linear regression with a Ridge penalty. Missing feature
values and scaling are fitted on training data only. Numeric inputs come from
MPO; lender information, DSA forecasts and report text are not training inputs.

The latest two editions are tested in publication order. Each fit uses only
older editions. The baselines are the earlier debt ratio and the most recent
older World Bank forecast for the same country/target year, falling back to the
earlier ratio when no such forecast exists. Countries repeat across editions;
these are successive outlook comparisons, not independent country samples.

After evaluation is saved, the final model is refitted on all eligible labels.
The latest displayed estimates come from the held-out edition model. They are
kept separate from the final refitted model's in-sample estimates. Driver charts
explain model behavior, not causal effects.

## Outputs

- `data/processed/mpo_country_year_panel.csv`: indicators by country, year and edition.
- `data/processed/mpo_projection_labels.csv`: next-year reference forecasts.
- `data/processed/mpo_model_data.csv`: earlier inputs joined to their labels.
- `outputs/mpo_ml/`: evaluation, training counts, latest comparisons, drivers and final model.
- `outputs/mpo_ml/evaluation_by_edition.csv`: errors, baseline availability and
  negative prediction counts separately for each tested edition and method.

Existing IDS lender tables remain optional context and are excluded from training.
Previous IDS/DSA notebook versions are preserved in
`data/archive/before_mpo_workflow/`; the older arrears classifier is archived under
`data/archive/before_projection_target/`.

## Initial result and limits

The first run has 850 labels across 146 countries and six editions. The two
held-out editions contain 281 comparisons. Regression MAE is **8.82 percentage
points**, versus **4.39** for the earlier debt ratio and **3.74** for the prior
forecast/earlier-ratio baseline. The regression is therefore experimental and
currently adds no demonstrated improvement over these baselines.

The edition-level MAE results below use the same held-out rows for all methods.
Errors are percentage points against the matching MPO projection, not subsequently
observed debt.

| Tested edition | Training rows | Test rows | Ridge MAE | Earlier ratio MAE | Prior forecast / earlier ratio MAE |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026 Spring Meetings | 569 | 141 | 10.46 | 4.50 | 4.50 |
| 2026 Annual Meetings | 710 | 140 | 7.17 | 4.28 | 2.98 |

Spring trains on the four 2024–2025 editions. No Spring test row has an older
eligible forecast for the same target year, so the prior-forecast baseline equals
the earlier ratio. Annual also trains on Spring 2026; 138 of its 140 rows have a
prior forecast for the same target year. Both tests target 2027, making Annual
partly a forecast-revision comparison. Annual errors are smaller for all methods,
but these results alone do not establish why. The two editions are development
evidence for any subsequent model selection, rather than fresh tests for tuning.

Five held-out estimates are negative: three in Spring and two in Annual. They are
invalid for a debt stock ratio and are retained in error reporting. The ML notebook
displays every negative prediction. Unusual Tonga and Zimbabwe source values
are recorded in `data/projections/mpo_source_notes.csv`. They have not been silently
corrected or removed. Their matching source components were checked, but source
and report reconciliation remains necessary before treating those labels as
reliable reference values. Large source revisions and extreme input values need
further investigation before improving or relying on the model.

## Five-country boosting comparison

`notebooks/wbg_boosting_comparison.ipynb` adds a separate experiment with five
inline code cells. The focus countries are India, South Africa, Vietnam, Brazil
and Indonesia. Each has six projection labels spanning three target years.
Training uses the wider eligible MPO country pool; evaluation reports these five
countries individually and together. The US and UK have no labels in this panel.

Install `requirements-boosting.txt` in the VEGA environment and select the
**Python (VEGA boosting)** kernel. The verified run used Python 3.10; exact package
versions and model parameters are saved in the run manifest.

```sh
.venv/bin/python -m pip install -r requirements-boosting.txt
.venv/bin/python -m ipykernel install --prefix .venv --name vega-boosting --display-name "Python (VEGA boosting)"
```

Candidates include the original Ridge, Huber-loss gradient boosting on the debt
level, Huber-loss gradient boosting on the change from the earlier ratio,
MAE-loss CatBoost on that change, and absolute-error XGBoost on that change. A change
prediction is added back to the earlier ratio to obtain debt/GDP. Fixed shallow
trees and regularization are starting settings, not tuned optima. Every model
uses the same 32 economic inputs; country identifiers remain outside the features.
Each training fold fits its own median imputer. The two simple baselines remain
in every comparison; XGBoost is an additional candidate rather than a substitute
for those anchors.

The notebook trains on strictly earlier editions. It selects a candidate from
the two 2025 comparisons and separately displays both 2026 comparisons. All of
2026 was already inspected, so these are development results, not a fresh test.
There are only ten 2026 focus-country comparisons: two per country, both targeting
2027. Report MAE in percentage points, RMSE, signed bias, largest miss, invalid
outputs and country-level errors. An aggregate win alone does not establish
improvement for all five countries. A promising model should beat both simple
baselines, improve across countries/editions, avoid invalid outputs and remain
stable under the source sensitivity; confirm that on a later unseen edition.
Observed-outcome forecasting accuracy still requires a separate evaluation.

The first fixed-setting run produced the following 2026 development MAE values
across the ten focus-country comparisons:

| Method | MAE (percentage points) |
| --- | ---: |
| Prior World Bank forecast / earlier-ratio fallback | 1.755 |
| Earlier debt ratio | 2.815 |
| Original Ridge | 3.729 |
| Gradient boosting, level | 2.189 |
| Gradient boosting, change | 2.307 |
| CatBoost, change | 2.385 |
| XGBoost, change | 2.434 |

All boosting candidates improve on Ridge in this group, but none beats the
prior-forecast baseline overall. CatBoost was the strongest ML candidate on the
2025 selection comparisons (MAE 1.870), while the simple prior-forecast baseline
still scored slightly better (1.846). Gradient boosting on the level is the best
ML result when looking back at 2026; that is not an independent selection result.
For Spring 2026 it improves on the baseline (1.998 versus 2.485), whereas in Annual
the prior-forecast baseline wins clearly (1.025 versus 2.380). No negative outputs
occurred in this five-country comparison. None of the source sensitivities
changed the conclusion that the prior-forecast baseline has lower overall MAE.

Outputs are saved under `outputs/mpo_boosting/`; `mpo_ml/` is preserved. The main
run retains all eligible source rows. A separately labeled sensitivity omits
Tonga and Zimbabwe from training, with the same five evaluation countries.
`flagged_source_component_checks.csv` confirms that the Spring/Annual 2026
2027 ratios match their own nominal USD and local-currency components. This is
internal consistency, not completed report reconciliation or approval to change
labels. The sensitivity is diagnostic and must not be selected after inspecting
its 2026 score as though it were a fresh result.

## What produces the World Bank reference?

The World Bank describes [MFMod](https://www.worldbank.org/en/programs/economicpolicy-macro-modeling/mfmod)
as a system of country macroeconomic models used to produce MPO. It links economic
behavior with national-account, fiscal and external-sector identities. Country
teams combine national data and other statistical sources with country-specific
assumptions. Debt and nominal GDP are projected within that economic framework.
The public series does not expose every assumption behind each country-edition
number. VEGA tests how closely a smaller statistical model can reproduce those
numbers from earlier indicators; it does not reconstruct the full MFMod process.

## DSA for RAG

`data/projections/dsa_rag_sources.csv` records the existing DSA source links for
context only. The register currently covers three Honduras reports; it is not a
complete country corpus or a built RAG index. The earlier DSA numeric label files
are not used by the new MPO notebooks.

Collect full DSA PDFs where available, and retain country, report/disclosure date,
forecast years, scenario, debt definition, source URL and page numbers for every
text/table chunk. Use assumptions, repayment risks, policy changes and stress
scenarios to explain the outlook. MPO country briefs can supplement countries
without a suitable DSA. Clearly identify later reports as later information.
Retrieved text supports cited context; it does not prove a prediction is correct.

Before a new model comparison, reconcile Tonga and Zimbabwe against their matching
Spring and Annual source editions. Record the nominal debt and GDP components,
currency, multipliers, reporting period, published ratio if present, and matching
report page. An unusual value remains in this experiment until evidence supports
a separately versioned correction.

For the first evidence pilot, obtain an official country PDF and retain its file
hash, source URL, publication/disclosure dates and extraction status. Extract
native page text first; use layout/OCR only where necessary. Each chunk should keep
country ISO3, document ID, PDF page, section/table, forecast years, scenario, units,
denominator and debt coverage. External debt and general government debt must stay
distinct. Retrieve by country and evidence available by the edition's publication
date; show later reports separately. The existing three Honduras links still have
recorded HTTP 403 download failures and no extracted text in this VEGA register.

Supply the explanation layer with the exact held-out estimate, MPO reference,
both baselines, their differences and cited passages. Keep model contributions
separate from fiscal factors discussed in reports. The broader app's page-based
extraction and country-scoped BM25 are possible starting points, but need edition
date filtering and the additional debt-definition metadata before VEGA reuse.

## Azure configuration context

The supplied `.env` screenshot identifies the settings below. This is configuration
context, not a successful connection test. No credential values are stored here.
The VEGA notebooks currently use local CSVs and do not load `.env`; setting these
variables alone does not connect the MPO experiment to Azure.

| Settings | Intended role and current code evidence |
| --- | --- |
| `AZURE_STORAGE_CONNECTION_STRING`, `BLOB_REPORTS_CONTAINER` | Key-based PDF storage; the screenshot names `international-debt-pdfs`. The app prediction reader still uses `DefaultAzureCredential`, so this connection string does not configure that reader. |
| `COSMOS_ENDPOINT`, `COSMOS_KEY`, `COSMOS_DATABASE` | Metadata/chunk storage; the screenshot names database `wgi_wdi`. No Cosmos client is wired into the current app backend or VEGA notebooks. |
| `COSMOS_REPORT_CONTAINER`, `COSMOS_CHUNKS_CONTAINER` | The screenshot names `international_debt_reports` and `international_debt_chunks`. Existence, partition keys and access remain unverified. |
| `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT` | The broader app reads these for optional cited answer generation. The screenshot names chat deployment `gpt-4.1-mini`; its availability has not been tested here. |
| `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | Planned vector retrieval. Current app report retrieval uses BM25 and does not consume this setting. |
| `AZURE_VISION_ENDPOINT`, `AZURE_VISION_API_KEY` | Optional image/OCR configuration; no current consumer was found in the app backend or scripts. |
| `AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT`, `AZURE_DOCUMENT_INTELLIGENCE_API_KEY` | Read by `app/backend/scripts/extract_invoices.py` for a separate invoice workflow. There is no VEGA DSA extraction integration yet. |

`DATABASE_URL`, `CORS_ORIGINS`, `RAW_DATA_DIR`, `WORLD_BANK_BASE_URL`,
`API_PROXY_TARGET` and `SCENARIO_RUN_LABEL` configure the broader application.
Its World Bank API base is separate from the Data360 MPO download used here.
The backend settings ignore unknown `.env` fields, so configured fields can remain
unused. Live authentication, private DNS/reachability, datastore bindings and
deployment capabilities must be checked before relying on these services.
