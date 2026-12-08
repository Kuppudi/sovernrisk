# VEGA — MPO government debt outlook

**Question:** What will this government's debt be next year, as a percentage of GDP?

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

## Run the notebooks in order

1. `notebooks/wbg_data_gathering.ipynb` — five code cells: collect MPO data, preserve
   editions, convert units, calculate ratios and yearly changes, show missingness.
2. `notebooks/wbg_ground_truth.ipynb` — four code cells: take next-year published
   debt ratios as reference labels and join earlier inputs from the same edition.
3. `notebooks/wbg_ml.ipynb` — five code cells: show training, compare baselines,
   display estimates and drivers, then refit on all eligible labels.

The notebooks contain section titles, inline code and visible outputs. There are
no custom helper functions, frontend or backend.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m ipykernel install --prefix .venv --name vega --display-name "Python (VEGA)"
.venv/bin/jupyter lab notebooks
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

One held-out estimate is negative, which is invalid for a debt stock ratio; it is
flagged and retained in error reporting. Unusual Tonga and Zimbabwe source values
are recorded in `data/projections/mpo_source_notes.csv`. They have not been silently
corrected or removed. Their matching source components were checked, but source
and report reconciliation remains necessary before treating those labels as
reliable reference values. Large source revisions and extreme input values need
further investigation before improving or relying on the model.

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
