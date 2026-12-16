VEGA: Visual Economic and Geospatial Analytics

# Use Case 1: Public finance and project funding review

**Current implementation · December 2026**

## Summary

VEGA helps analysts see where a country's public finances are under pressure and
review how funded projects are performing. Analysts start with the country map
and debt outlook. The project research chat is designed to list projects and
programs by funder, such as the World Bank, ADB, or IMF, and cite reports on
what was promised, what was delivered, and where results fell short. Analysts
can use that evidence to identify funding that merits review and compare
alternatives before deciding whether to redirect it.

## 1. Purpose

Help government and development analysts see where a country's finances are
under pressure and examine projects and programs funded by development lenders
and donors.
The aim is to identify projects that may not be delivering enough public value,
understand which projects show stronger results, and give decision makers
evidence to consider when reviewing or reallocating funding.

The country debt picture gives analysts context for project review. Project-level
funding and results are needed to compare projects. A national debt-to-GDP
projection by itself cannot show whether a particular project helped or hurt the
debt ratio.

The longer-term goal is to help analysts prioritize public resources. The
application should surface evidence and options for human review. It should not
automatically stop funding or reallocate a budget.

## 2. Current application

The current VEGA screen lets the reader select a country on a map, view its
relative debt-pressure score, see recent debt and the World Bank's published
projection, and ask country questions in a research chat. The score and chart
help frame the country's finances. They do not contain project-by-project funding
or impact results.

Countries outside the selected World Bank release, or missing required measures,
are shown as unavailable. The score is not a probability of default.

The project ingestion script prepares project, program, and financing records
linked to reports and can publish them to Azure. The project lookup and report
retrieval still need to be connected to the VEGA chat. See the
[Copilot runbook](../VEGA_RAG_COPILOT.md) for setup and the list of data sources.

## 3. Intended analyst workflow

1. Select a country and review its debt, fiscal position, and published outlook.
2. Filter a structured project and program list by country and funding
   institution, and view each record's amount, dates, and status.
3. Compare planned results with measured results, spending, delivery progress,
   and ongoing costs.
4. Examine whether evidence suggests that a project is meeting its purpose and
   supporting public finances. Show the evidence, its source, and any gaps.
5. Flag projects for further review when results are weak, costs are rising, or
   evidence is incomplete. Show other projects with stronger documented results
   as options for analysts to assess.
6. Let authorized people decide whether to continue, change, reduce, or redirect
   funding, and record the reasons and evidence for that decision.

## 4. Current country data and its source

The numerical data comes from the World Bank's [Macro Poverty Outlook (MPO)
dataset](https://data360.worldbank.org/en/dataset/WB_MPO). The MPO file includes
economic and government-finance measures, country labels, reference years, and
separate Spring and Annual Meetings releases. Each release is kept identifiable
because the World Bank may revise its estimates and forecasts between releases.

The workflow uses general-government debt as a share of GDP. This includes
domestic and external government debt. It is different from external debt as a
share of GDP or GNI.

The input measures cover:

- Government debt, budget balances, revenue, spending, and interest payments
- GDP, economic growth, consumer inflation, and the GDP deflator
- Exports, imports, investment, consumption, the current account, and net foreign
  investment flows

The notebooks calculate ratios such as debt divided by GDP and changes from the
previous year. The forecasting experiment uses 32 numeric inputs: 16 measures
and their year-to-year changes. It uses MPO data only. Country reports are
separate evidence for the research chat, not numeric training inputs.

## 5. Country groups and debt-pressure score

The notebook uses K-means, an unsupervised method, to group country-years with
similar values for four measures: debt/GDP, interest payments compared with
revenue, the primary budget balance, and real GDP growth. It learns three groups
from 851 earlier records. The country card shows the assigned group: lower debt
and interest costs, higher debt and interest costs, or weaker budget balance and
slower growth. In the 2025 profile, the groups contain 90, 37, and 15 economies
respectively.

The displayed score is calculated separately. It ranks countries on those four
measures and gives each measure equal weight. Higher debt and interest, a weaker
primary balance, and slower growth raise the score. The score runs from 0 to 100
and shows relative debt pressure within the countries in that release. It is not
a supervised ML prediction, default label, or calibrated probability.

The October 2026 MPO release contains 149 economies. In the saved dashboard
snapshot, 142 have all four inputs for a score and 140 have a 2027 debt
projection. Coverage can differ by release and measure.

## 6. Debt forecast experiment

The supervised learning experiment tries to estimate the World Bank's next-year
debt/GDP projection using earlier indicators from the same MPO release. For
example, the 2026 Annual Meetings release pairs 2025 inputs with its published
2027 debt projection. Countries may report on fiscal years, so the years preserve
the source's own reporting periods.

The first model is Ridge regression. It learns how the economic measures have
related to the following year's change in debt/GDP in older records. The notebook
tests it on later records and compares it with two simple references: keeping
the earlier debt ratio, and using an earlier World Bank forecast for the same
country and target year when one exists.

On the current broad-country test, Ridge's mean absolute error is 5.57 percentage
points. Keeping the earlier ratio gives 5.39 points, and the earlier World Bank
forecast comparison gives 3.74 points. Ridge has not improved on those reference
methods in this test.

A separate notebook compares gradient boosting, CatBoost, and XGBoost on India,
South Africa, Vietnam, Brazil, and Indonesia while training on the wider country
pool. In its inspected 2026 results, the lowest boosting error is 2.19 points.
The earlier World Bank forecast comparison is 1.76 points. There are only ten
focus-country comparisons in that 2026 test, so this is early development
evidence rather than a dependable accuracy result.

The dashboard chart currently shows the **World Bank's published projection**.
The experimental ML estimate is saved separately and is not used in place of the
World Bank projection. These experiments measure agreement with World Bank
forecasts, not accuracy against debt that was later observed.

## 7. Project and funding data needed

The project portfolio should be a saved, source-linked dataset. Keep a project
record separate from its financing records so a project with several funders
can be listed under each institution without duplicating or losing its identity.
Keep funders (the institutions providing financing) separate from vendors or
contractors (organizations supplying goods or services). The dataset needs
fields such as:

- Country, project identifier, project name, sector, location, and implementing
  organization
- Funding institution, financing instrument, approved amount, commitments,
  disbursements, currency, and dates
- Vendor or contractor and contract award/payment details when the source
  publishes them; missing contract data must remain visibly unavailable
- Original purpose, intended beneficiaries, milestones, and measurable results
- Actual spending, completion status, delays, operating and maintenance costs, and
  independent evaluations
- Links between funding, project activities, and results, with publication dates
  and source references

The ingestion script collects World Bank Projects & Operations records and
evaluation ratings, ADB sovereign project and financing data from its IATI
feeds, and IMF lending arrangements as **program** records. Government budget,
procurement, and monitoring records can fill gaps in actual spending,
contractors, and delivery.

Preserve each provider's project or arrangement ID and original source URL. Keep
one funding row per institution and financial transaction, and do not merge
records on project name alone. Coverage, currency, commitment versus
disbursement, and reporting dates must remain visible when records are combined.
A funder name or a country-level debt change alone is not proof that a project
succeeded or failed.

Project impact on debt/GDP needs careful analysis. That ratio can change because
of GDP, exchange rates, interest costs, fiscal decisions, and other events outside
a project. Compare each project's actual results and costs with its stated goals,
and clearly distinguish observed results from an estimate of wider economic
impact. Do not claim that a project reduced debt unless suitable evidence supports
that conclusion.

## 8. Research chat and reports

The project research chat should use two connected evidence stores:

- Query structured project, program, funder, and financing rows for exact
  questions such as “List ADB-funded projects in Vietnam.” Use database filters
  to form the list and calculate any totals; do not rely on vector search for
  exact lists or financial arithmetic.
- Store project and program PDFs in Blob, and index their extracted page passages
  with project IDs, funder, country, publication date, and source links. Retrieve
  these passages to explain objectives, progress, reported results, and risks.

The chat can combine the structured results with cited report passages. Embedding
project descriptions can help find related records, but embeddings are an
additional search aid, not the authoritative project list. The documents can
support statements about project delivery; they do not by themselves establish
that a project caused a change in national debt/GDP.

The current VEGA chat is not yet connected to a project portfolio or Cosmos DB
vector search. Report availability varies by country, so the chat must say when
it cannot find a supporting passage. It can explain debt pressures and cite
available sources. It does not yet list projects or programs by funding
institution.

The project research assistant should answer questions such as:

- List projects or programs financed by a named institution in this country,
  showing the source, amount, currency, dates, and current status available.
- Which funded projects in this country are over budget, delayed, or missing
  reported results?
- What outcomes were promised, and what results have been reported so far?
- Which projects have stronger evidence of reaching their goals for the money
  spent?
- What are the documented costs, remaining commitments, and operating costs if a
  project continues?
- What evidence and uncertainties should analysts consider before reviewing
  future funding?

Answers about project performance should cite project and evaluation records.
Summaries should label missing information and distinguish reported amounts from
calculated totals or estimated impacts.

## 9. Current files

- `app/vega/notebooks/wbg_data_gathering.ipynb` prepares the country-year data
  and the four measures used for the score.
- `app/vega/notebooks/wbg_risk_assessment.ipynb` learns country groups,
  calculates scores, checks Ridge forecasts, and exports the map snapshot.
- `app/vega/notebooks/wbg_boosting_comparison.ipynb` compares Ridge, gradient
  boosting, CatBoost, and XGBoost for the five focus countries.
- `app/vega/data/processed/` contains the prepared MPO tables and source details.
- `app/vega/outputs/` contains model comparisons and experiment results.
- `app/frontend/public/vega/risk.json` is the saved score and outlook data read
  by the app.
- `app/backend/app/api/vega_chat.py` serves the country research chat.
- `app/vega/ingest_project_rag.py` collects and publishes project records,
  financing data, and report passages for the project research chat.

See the [VEGA notebook guide](../../app/vega/README.md) for data preparation,
the meaning of each notebook, and local commands.
