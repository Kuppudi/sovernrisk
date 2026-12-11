# World Bank Research Agent: Evaluations and Improvement Guide

This guide plans evaluations for the country and economic research agent and records the evaluation evidence already in VEGA. The agent should answer questions about World Bank economic data and country reports, show publication dates and units, use traceable citations, and report when its sources do not support an answer.

## Proposed system

The research agent can combine three sources through explicit tools:

1. **Structured World Bank data** for indicator values, country/year comparisons and published MPO outlooks.
2. **RAG over World Bank reports** for qualitative analysis, assumptions and country context.
3. **VEGA models and derived measures** for experimental debt outlook comparisons and descriptive peer/risk profiles.

MCP provides a standard way for the model to discover and call tools. Start with narrow read-only tools such as `get_country_indicator`, `compare_country_indicators`, `get_mpo_outlook`, `search_country_reports` and `get_vega_assessment`. Give every result its country, source, edition/publication date, reference period, unit and URL/page when applicable. The server must enforce country, date and release filters; the model must not be responsible for access control. Log tool names, validated arguments, result IDs, errors and timing so a failed answer can be traced to the retrieval or tool step.

```text
Question
  -> research agent
       -> MCP structured data tools -> World Bank indicator/MPO records
       -> MCP search tool           -> retrieved country report passages
       -> MCP assessment tool       -> VEGA profile/model evidence
  -> answer with facts, dates, units and citations (or a clear abstention)
```

Keep the agent's narrative separate from values that can be calculated or queried exactly. Use deterministic code for arithmetic, ranking and tabulation. Treat retrieved documents as untrusted evidence, not instructions.

## Evaluation plan

Maintain a versioned set of reviewed cases. Each case should include a stable ID, question, country, information cutoff date, source snapshot/release, expected facts and units, supporting document/page IDs, acceptable or required tools, and whether the agent should answer, qualify the answer or abstain. Group related questions and documents together when creating train, tuning and final evaluation splits so that near-duplicate material does not leak between them.

Begin with a pilot of about 100 cases across several task types; report counts and uncertainty, and add cases based on failures. Include:

- Exact indicator lookup: value, unit, country and reference year.
- Time comparisons: say which years, definitions and release vintages are being compared.
- MPO forecasts: retain forecast label and publication edition; do not call a forecast an observed outcome.
- Report questions: retrieve the supporting passage and cite its report date and PDF page.
- Contradictions/revisions: surface differing vintages or definitions instead of silently choosing one.
- Missing evidence: say what is unavailable and avoid filling gaps from model memory.
- Tool behavior: select the appropriate structured or document tool, pass the correct ISO3/year/release, and avoid unnecessary calls.
- Robustness: aliases, misspellings, multiple countries/years, irrelevant or prompt-injection text in source documents, and questions outside corpus coverage.

Run a fixed evaluation suite whenever the prompt, model, embedding model, chunking, retrieval, MCP schemas, source snapshot or ML features change. Preserve the old run and compare the new run against it. Never tune on the locked final set. Use deterministic tests for numbers, units, dates, IDs, filters and citations; use model-based judges for open-ended relevance, groundedness and completeness, and audit a sample of judge decisions with human reviewers.

### RAG measures

- **Recall@k / hit rate@k:** did at least one labeled supporting passage appear in the first k results?
- **MRR or nDCG@k:** were the most useful passages ranked near the top?
- **Citation precision:** does each cited source actually support its attached claim?
- **Citation coverage:** do material factual claims have a citation?
- **Groundedness:** are factual statements supported by the retrieved context?
- **Completeness and abstention:** are key requested facts covered, and does the agent decline unsupported claims?

Capture retrieval results separately from the final answer. This distinguishes missing/bad retrieval from answer-generation failures. Azure AI Foundry has RAG evaluators for retrieval, groundedness, relevance and response completeness; the document-retrieval evaluator requires query relevance labels. Treat model judges as diagnostics, not ground truth.

### MCP and agent measures

Score task completion, correct tool selection, argument correctness, tool-output use, citation/provenance preservation, and appropriate abstention. Track tool failures, duplicate calls, latency and token/model cost as operational measures. For a question that requires a precise value, assert the exact tool call and arguments. For qualitative tasks, allow more than one valid tool path when the result remains correct and cited.

### ML measures

Define the target and intended interpretation before comparing models. For numeric debt-ratio targets, report MAE and RMSE in percentage points, signed bias, largest errors, valid-output rate, coverage, and country/edition breakdowns. Compare to simple baselines on the same rows. Split by publication time and preserve historical source vintages to avoid future information leaking into features. Reserve later editions or later observed data as a final test set. A model agreeing with a published forecast is not thereby validated as a forecast of the eventual outcome.

The risk score and K-means peer groups are descriptive constructs rather than supervised predictions. Evaluate them for coverage, sensitivity to scaling/feature choices and source revisions, stability over releases, and whether the resulting profiles are understandable and useful to the intended users. Do not infer default probabilities, causal drivers or objective country risk from them without separately defined labels and validation.

## How results should guide changes

| Failure evidence | First place to investigate |
|---|---|
| The required source or observation is absent | Data coverage, source refresh, vintage and ingestion checks |
| The evidence exists but is not retrieved | Country/year/release filters, metadata, chunking, embeddings, hybrid retrieval or reranking |
| Correct evidence is retrieved but misquoted or omitted | Prompt, answer schema, context ordering and generation model |
| A tool is selected incorrectly or gets wrong arguments | MCP tool names/descriptions/schema, validation and orchestration |
| Arithmetic or an exact list is wrong | Replace free-form generation with deterministic computation/query results |
| A model loses to a baseline or fails certain countries/editions | Target construction, source quality, leakage, features, model and temporal validation |
| The answer is unsupported but confidently stated | Evidence requirements, abstention behavior and adversarial test cases |

Fine-tune only after repeated evaluation failures show a behavior pattern that prompt/schema/orchestration changes do not address. Fine-tuning examples should use reviewed answers paired with the evidence and tool results the agent is expected to receive. Keep a separate validation set for training choices and an untouched final set for the final comparison. Refresh changing facts through World Bank data and retrieval; fine-tuning is not a substitute for current sources.

## Existing VEGA country-risk and clustering evaluations

These are notebook experiments on the World Bank Macro Poverty Outlook (MPO). They are **not evaluations of the proposed research agent or its RAG/MCP behavior**. Their labels and test limits should remain attached to any future agent answer that uses them.

### Debt forecasting experiment in the risk-assessment notebook

`app/vega/notebooks/wbg_risk_assessment.ipynb` learns four peer groups from older country-year rows, then tests Ridge predictions of next-year debt/GDP against later years from the prepared MPO history. The notebook reports:

- 851 rows used to learn groups, covering 2015–2020.
- 2,104 training rows and 426 later test rows, with target years 2023–2025.
- 142 experimental forecasts and zero negative predictions in that particular test.
- Earlier debt-ratio baseline MAE: **5.390 percentage points**.
- Ridge MAE: **5.574 points**.
- Ridge plus peer-group features MAE: **5.574 points**.

In this experiment, adding peer-group features did not change the displayed aggregate result, and Ridge was slightly worse than the earlier-ratio baseline. The notebook says its historical inputs use revised data from one later release. It is therefore not a publication-date matched, real-time forecast test, and it does not establish accuracy against subsequently observed debt.

The same notebook exports a 0–100 relative score by averaging within-release percentile ranks for four inputs: government debt, interest/revenue, primary balance and real GDP growth. This score is not trained against a default or distress outcome. The notebook does not report discrimination, calibration, outcome lift or external risk-label validation for this score.

### K-means clustering and peer profiles

The clustering step clips extreme values at fitted bounds, applies a common scale, then fits `KMeans(n_clusters=4, n_init=10, random_state=42)` on earlier rows. It predicts groups for 2025 country profiles. The saved notebook output reports 851 training rows, 142 of 149 economies with all four inputs in 2025, and peer-group counts of **85, 5, 32 and 20** among the 142 complete profiles. It also displays group medians and uses distance within group to show three nearby countries.

Those are descriptive diagnostics. I found no reported silhouette score, alternative-k comparison, bootstrap/stability analysis, held-out cluster assignment analysis or expert validation that the four groups are meaningful. The small five-country cluster deserves particular inspection. Cluster labels are arbitrary IDs and should not be presented as ordered risk grades.

### Broader MPO edition experiments in the companion notebooks

`app/vega/notebooks/wbg_ml.ipynb` evaluates a Ridge regression against the published next-year MPO debt projection across two held-out 2026 editions. Its 281 held-out comparisons yield **8.82-point MAE** for regression, compared with **4.39** for the earlier debt ratio and **3.74** for the previous-WB-forecast/earlier-ratio baseline. The model underperforms both baselines overall; five regression outputs are negative. The target is the World Bank's published forecast, not the eventual observed debt.

`app/vega/notebooks/wbg_boosting_comparison.ipynb` compares Ridge, Huber gradient boosting, CatBoost and XGBoost on a five-country 2025 selection set. In that small development set (10 comparisons), CatBoost change prediction has **1.870-point MAE**, while the prior-forecast baseline has **1.846**. On the inspected 2026 comparisons, the prior-forecast baseline remains best overall. The 2026 comparisons were already inspected, so they are development evidence rather than an untouched final test. The results also flag negative predictions in the broader Ridge experiment and source-reconciliation concerns for some MPO values.

These experiments answer different questions and use different samples. Do not combine their MAEs as if they were one evaluation. Details and per-edition outputs are in `app/vega/README.md` and `app/vega/outputs/`.

### Current RAG and agent evaluation status

I found a proposed country research chat and RAG retrieval implementation, plus a project-source collection/publishing workflow. The current code should be evaluated against a frozen, labeled set before claiming RAG quality. This review did not find a scored query/passages/answer benchmark with recall, citation support, groundedness or abstention results, nor an MCP agent evaluation report. Treat those measures as **not yet evaluated**, rather than as zero or as passing.

## Suggested first deliverable

1. Freeze a small World Bank snapshot and its publication dates.
2. Write and human-review the first ~100 cases, including answer facts, supporting passage IDs/pages and acceptable tools.
3. Add deterministic checks for structured values, time/units, citations and tool arguments.
4. Run the current retrieval and answer stack; save retrieved passages, responses, tool traces, metrics and versions as a baseline.
5. Inspect failures, change one part at a time, and rerun the same cases. Keep a final untouched set for the final claim.
6. Add observed-outcome forecast evaluation only when matching, dated outcomes and as-of feature data are available.

Evaluation references:

- [Microsoft Foundry RAG evaluators](https://learn.microsoft.com/en-us/azure/foundry/concepts/evaluation-evaluators/rag-evaluators)
- [Microsoft Foundry agent evaluators](https://learn.microsoft.com/en-us/azure/foundry/concepts/evaluation-evaluators/agent-evaluators)
- [MCP tools specification](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- [Scikit-learn model evaluation guidance](https://scikit-learn.org/stable/modules/cross_validation.html)
