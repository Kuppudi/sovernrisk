# Data sources, imports, and definitions

The [VEGA notebook guide](../app/vega/README.md#data) describes the World Bank Macro Poverty Outlook (MPO) tables used by the country risk dashboard. The import commands below support the separate economic-indicator and legacy default research workflows.

## Importing official data

Run commands from the project root with its Python environment active. `DATABASE_URL` selects the database receiving the rows. A local import does not update Azure unless that URL targets Azure and the network permits the connection.

### World Bank first

World Bank registers country names, regions, and income groups. Register each country before importing it from another provider:

```sh
python -m backend.ingestion.cli --countries USA IND BRA DEU JPN ZAF --start-year 2015 --end-year 2025
```

This command remains unchanged. `--source world-bank` is optional.

For the global WDI panel, omit `--countries` and pass `--all-countries`:

```sh
python -m backend.ingestion.cli --all-countries --start-year 2015 --end-year 2025
```

The global import covers all country/economy entries, excludes regional aggregates,
and includes ten indicators. Total GDP (`NY.GDP.MKTP.CD`, current US$) joins
GDP growth, GDP per person, inflation, exports, imports, current account balance,
reserves (months of
imports), external debt (% of GNI), and debt service (% of exports of
goods, services, and primary income). The snapshot retains explicit missing
values and the World Bank source revision for each indicator.
Use `--wdi-downloads DIRECTORY` to reuse saved World Bank per-indicator CSV
archives named `INDICATOR_CODE.zip`.

The World Bank frontend now reads the official download API through App Service,
with a five-minute memory cache and no observation writes. The API supplies all
ten World Bank indicators, paginated history and complete filtered CSV exports.
The public dashboard selects a country on a zoomable map and shows compact
fundamentals plus a selectable-indicator 2015–2025 history graph. A right-hand
toggle switches the map between default risk and GDP growth. Default-risk values
remain unavailable pending validation. AI / RAG is presented as Coming soon.
Versioned imports remain available
for ML training and earlier history through the stored-data API. Source gaps,
including unavailable 2025 values, remain explicitly missing.

See [the RAG architecture](RAG_ARCHITECTURE.md) for country PDF discovery,
processing, page-cited retrieval, Azure OpenAI configuration and the additive
database migration required for report research.

### IMF fiscal indicators

```sh
python -m backend.ingestion.cli --source imf --countries USA IND BRA DEU JPN ZAF --start-year 2015 --end-year 2025
```

Four annual series come from the official [IMF DataMapper v2 API](https://www.imf.org/external/datamapper/api/):

| Stored indicator code | Meaning | Dataset |
|---|---|---|
| `IMF.WEO.GGXWDG_NGDP` | General government gross debt / GDP | World Economic Outlook |
| `IMF.WEO.GGXCNL_NGDP` | General government net lending or borrowing / GDP | World Economic Outlook |
| `IMF.FM.GGXONLB_G01_GDP_PT` | General government primary balance / GDP | Fiscal Monitor |
| `IMF.FM.GGR_G01_GDP_PT` | General government revenue / GDP | Fiscal Monitor |

All four use percent of GDP. IMF codes never replace World Bank observations. Provider descriptions, release names, modification dates, and projection cutoffs remain in the raw archive and snapshot manifest. A modification date is not a first-publication date.

Only completed calendar years before every selected series' `projection-year` are allowed. Changed cutoffs, datasets, or units fail validation. Earlier years may contain IMF estimates and revisions. Latest downloaded vintages are not proof of information available at a historical prediction date.

Missing years remain gaps. Explicit nulls remain null; zero stays zero. Every requested country needs at least one numeric observation, while individual indicators may have gaps. Import at most 60 countries per run and run one import at a time. Identical refreshes add audit records without duplicating observations; revisions create new immutable snapshots.

No added API key is needed for this connector. Follow [IMF statistical-data terms](https://www.imf.org/en/About/copyright-and-terms.) and attribute IMF and the named dataset. This project is for noncommercial learning, not LLM training on IMF publications.

### Asian Development Bank

```sh
python -m backend.ingestion.cli --source adb --countries IND JPN --start-year 2015 --end-year 2025
```

ADB covers Asia/Pacific economies, not all countries. Of the initial six imported countries, use India and Japan. An unsupported country fails with an explanation; it is never silently skipped. Register other economies with the World Bank command first. The connector maps ADB's country codes to ISO3 explicitly (for example `PHI` to `PHL`). It excludes subnational areas.

| Stored indicator code | Meaning | Unit |
|---|---|---|
| `ADB.DF_IL.RAFA_USD_TOT` | Total international reserves | million US$ |
| `ADB.DF_EXT_DEBT.DT_AMT_DLXF_CD` | Principal repayments on long-term debt | million US$ |
| `ADB.DF_EXT_DEBT.DT_INT_DLXF_CD` | Interest on long-term debt | million US$ |

The official [KIDB SDMX API](https://kidb.adb.org/api) supplies country/indicator catalogs and CSV data. The connector spaces requests at least 3.1 seconds apart, including retries, to stay under its 20-request/minute limit. Run only one import at a time.

Reported USD multipliers are normalized to millions. Original units, statuses, dataflow version, reference years, footnotes, methodology, and upstream data sources remain in the manifest and raw archive. ADB does not provide detailed descriptions for the two debt series in its catalog; the stored definition discloses that absence. No description is invented.

These are total long-term debt cash flows, not individual loan repayment outcomes. Country/series coverage differs: Japan may have reserves but no external-debt series. Missing years stay absent, explicit missing values stay null, and known forecast or unrecognized observation statuses fail validation. Estimated/provisional history is allowed and identified in source metadata. Annual reference periods can differ across countries. Provider revision dates remain unknown when not supplied.

ADB republishes IMF reserves and World Bank debt data for these series. Keep their provenance, but do not count them as independent evidence or treat correlated series as extra training examples. This small connector prepares data-engineering practice, not a completed global modeling dataset. Follow [KIDB terms](https://kidb.adb.org/terms).

### Azure Quick Deploy

1. Download the GitHub Actions `app-service` artifact, extract its outer archive, and upload the inner `app-service.zip` to Quick Deploy.
2. Enable server-side build. Use Python 3.13 and startup command `bash startup.sh`.
3. After deployment, open a new App Service SSH session. Its existing database URL and VNet connection are reused; no new Azure service or API credential is needed.
4. Run `cd "$APP_PATH"`, then the IMF and ADB commands above. Existing World Bank rows register the six countries. These features do not change the schema or require a new migration.
5. Open Indicators and select an IMF series. Check its Source, compare a country, or export CSV. Models remain unavailable.

App Service imports use `RAW_DATA_DIR=/home/sovereignrisk/raw`. Back up archives with the database. Scheduling, Blob storage, expanded country coverage, ML labels, and training are separate features.

## Indicator dictionary

Names/definitions come from the provider. WDI mappings live in `backend/ingestion/indicators.py`; IMF mappings live in `backend/ingestion/connectors/imf.py`. New provider codes are namespaced; WDI codes are unchanged. See [the import instructions](#importing-official-data) for the IMF series table.

ADB mappings live in `backend/ingestion/connectors/adb.py`. Its three series use million US$, with original USD multipliers and per-row source/reference/status metadata preserved. Missing detailed catalog descriptions are explicitly disclosed. ADB and IMF omit unavailable years, so gaps are retained rather than requiring WDI's rectangular response contract.

| Code | Meaning | Unit |
|---|---|---|
| `NY.GDP.MKTP.KD.ZG` | GDP growth | annual % |
| `NY.GDP.PCAP.CD` | GDP per capita | current US$ per person |
| `FP.CPI.TOTL.ZG` | Consumer inflation | annual % |
| `NE.EXP.GNFS.ZS` | Exports of goods and services | % of GDP |
| `NE.IMP.GNFS.ZS` | Imports of goods and services | % of GDP |
| `BN.CAB.XOKA.GD.ZS` | Current account balance | % of GDP |

Provider: [World Bank Indicators API V2](https://datahelpdesk.worldbank.org/knowledgebase/articles/889392-about-the-indicators-api-documentation), WDI source `2`. Exclude aggregates (`region.id = NA`). ISO3 codes must also exist in the provider's non-aggregate country catalog; only requested countries are stored. Country classifications are provider metadata.

- `countries`: ISO3, name, region, income group.
- `indicators`: unique provider code, name/definition, curated category/unit, source FK.
- `observations`: country/indicator FKs, annual period as `YYYY-01-01`, nullable finite value, nullable first-publication date, nullable response revision date, UTC first retrieval, dataset FK. Unique by country/indicator/year/version; indexed by series/year.
- `data_sources`: provider, API URL, license caveat, last successful check.
- `ingestion_runs`: UUID, source, start/end, status, validated row count including nulls, sanitized error, snapshot FK on success. Identical refreshes create audit runs without duplicate observations.
- `data_snapshots`: SHA-256 identity, first creation, source FK, original JSON path, scope/indicator manifest. Raw archive includes fetched pages and normalized country/indicator/observation metadata.
- `rating_events`: empty until authorized data exists; agency, country, instrument/issuer scope, currency basis, effective date, prior/new rating, event type. Unique by scope/date.
- `model_versions`: reserved model name/version, trained date, artifact URI, metrics, feature schema. A row does not authorize serving.
- `predictions`: reserved country/as-of/model/snapshot references, nullable outputs, generated time. Probability is constrained to [0,1]. No fabricated rows.

`retrieved_at` and `latest_successful_refresh` describe collection. Revision date does not establish first publication or individual-observation revision. `observation_count` includes retained vintages and missing rows, not just latest usable values. Default queries choose the most recently checked snapshot per series/year; `dataset_version` retrieves a specific snapshot.

Reject non-finite values, booleans, numeric strings, unexpected countries/indicators/years, conflicting duplicates, incomplete responses, and provider error envelopes. Nulls are never imputed. Back up raw files with the database. Review dataset-specific licensing and third-party restrictions before redistribution.

The map endpoint returns one selected indicator and exact observation year per imported country, using the latest successfully checked version. A missing row and a reported null both stay uncolored; `observation_year` distinguishes an absent row from an explicit missing observation. Country shape geometry is a separate locally bundled Natural Earth dataset, documented in `frontend/public/maps/README.md`; its presence does not imply economic data coverage.

## 2025 coverage and model accuracy

The counts here describe the earlier default-risk research snapshot.

World Bank WDI released 2025 national-accounts and population data in its July
2026 update. Refresh the official archive before assuming 2025 GDP is missing.
Different indicators and economies still have different reporting coverage.
[World Bank release notes](https://datatopics.worldbank.org/world-development-indicators/release-note/jul-2026.html).

The IMF October 2026 WEO dataset is an alternative for macroeconomic indicators
such as growth, inflation and fiscal statistics. Some data remain preliminary,
estimated or projected. The WEO documentation explains the distinctions and
why values can differ from other statistical sources.
[WEO dataset](https://www.imf.org/external/datamapper/datasets/WEO),
[WEO data-status and revision FAQ](https://data.imf.org/en/Datasets/WEO/Frequently-Asked-Questions).

An additional source cannot guarantee forecast accuracy. Before using a value
as a model feature, preserve provider, edition/revision, units, reference period,
retrieval time and actual/estimate/projection status. Match definitions, then
evaluate the same provider/fallback policy across historical train/validation/test
periods. Filling only the latest inference year with a new provider can create
a distribution change that the historical evaluation did not test.

In particular, IMF general-government debt as percent of GDP is a different
feature from WDI external debt as percent of GNI. End-period and annual-average
inflation also differ. Those values cannot silently replace one another just
because their labels contain debt or inflation. Current IMF fiscal ingestion
preserves its own codes and units separately.

This feature does not automatically overwrite WDI with IMF values. It expands
scoring beyond the labeled test cohort, uses documented bounded historical
carry-forward, and exposes remaining coverage gaps. The four-feature minimum
prevents unsupported scores for economies with too little recent input data.
The default scope includes territories/economies as well as sovereign countries;
sovereign-default label coverage and applicability are not universal.

As of the existing verification snapshot, 194 of 217 economies meet the minimum
for 2025 reference inputs after at most two years of carry-forward. The remaining
23 require more suitable data. All 217 receive coverage rows; a null score is
not replaced with a zero or an all-median default probability.
