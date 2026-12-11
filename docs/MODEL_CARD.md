# Model card · production models unavailable

## Selected RFP assistant scope · 2026-12-01

The proposed RFP assistant uses PDF analysis, retrieval, and document generation;
it is separate from the sovereign prediction models described below. Selection
of this feature does not implement agents, train a new model, or establish model
validation. See `use-cases/rfp-response-assistant.md` for the design and acceptance
criteria.

## Runnable local simulator and second text model · 2026-12-01

A separately prepared local gradient-boosting research run uses the existing real
1990–2025 snapshot and official label workbook (1,510 eligible full-history rows,
101 issuers). It is stored outside Git and does not replace the Windows bundle.
The minimal local UI exposes actual country inputs/source years, baseline/stress
results, JSON export and cited report context. Historical-range flags do not
establish valid causal stress scenarios or calibrated country limits.

The second supervised model combines nine numerical inputs with TF-IDF report text
and logistic regression. It uses 334 eligible country-year examples across 70
issuers, including 32 onsets, from a corpus of 1,180 official country reports.
Historical document/disclosure dates and publication recency constrain selection.
Original historical text versions are not independently verified. A numerical-only
logistic comparator is evaluated on the same cohort and splits. Test Brier is
0.07215 for that comparator versus 0.07278 for numerical + text: text has not
demonstrated improved probability accuracy. Only 11 onsets occur in the test split.

The model is refitted on the full eligible history after evaluation for local
research scoring. The earlier metrics do not independently validate this refit.
It returns a separate experimental estimate, holds report text fixed during
numeric shocks, and reports unavailable if a recent country report is absent.
Calibration and vintage-aware/prospective validation remain incomplete. Report
retrieval supplies context, not verified feature attribution. See
`use-cases/use-case-1-local-demo.md` for the current run and its limitations.

## Original local scenario research integration · 2026-11-24

An optional local engine can score fixed growth/inflation/debt-service input
perturbations with a supplied latest-research artifact and matching frozen input
snapshot. Baseline reproduction, artifact hash, feature schema, source years,
dependency version and prediction-bundle provenance are checked. Real-country
verification awaits the user's Windows artifacts. Synthetic tests do not validate
country risk estimates or the economic plausibility of preset magnitudes.

This is conditional model sensitivity, not causal policy simulation. Other features
stay fixed; economic feedback is not modeled. Unchanged/decreasing outputs are
retained, no uncertainty intervals are claimed, and the no-ongoing-default
assumption remains unverified. Preset magnitudes are provisional demo assumptions.
No production scoring approval, hosted model artifact or new calibration is
established. See `use-cases/use-case-1-phase-1.md`.

## Latest-data conditional research estimates

The default local runner now evaluates the chronological experiment first,
then refits its selected learner on all eligible labeled history and scores
the full country/economy catalog separately. The default download starts in
1960. Inputs use the last complete year as reference with a two-year outcome
lag, and may carry forward by at most two years under the same evaluation policy.

For a 2026 run, reference year 2025 maps to outcome year 2027. Current default
status is unverified; estimates assume no ongoing default at forecast origin.
Inference outside labeled-country coverage is marked as extrapolation. At least
four recent features are required. Missing-country data remains explicit, and
some catalog entries are territories rather than sovereign issuers.

The full-history fit has a separate artifact and metadata. Earlier test metrics
describe the pre-refit experiment, not an independent evaluation of that fit.
Calibration, vintage-aware validation and subgroup assessment remain incomplete.
The green/yellow/red bands (<10%, 10–<50%, ≥50%) are presentation categories for
model estimates; they are not validated credit-risk classifications or promises
of safety/default. Schema-1 historical bundles remain supported.

An offline sovereign default-onset experiment is implemented in
`ml/default_training.py` and `ml/notebooks/default_training.ipynb`. It is
retrospective research. Production validation and live forecasting remain
incomplete. The optional Blob results adapter can serve held-out historical probabilities, explicitly
marked as research with their outcome/feature years. It serves JSON outputs,
not serialized model artifacts. No SHAP explanations are implemented.

Intended use: sovereign credit and loan-repayment risk analysis for development-finance lenders, other financial institutions, and insurers. This is the product focus, not a claim that a repayment/default model has already been trained. A repayment outcome, time horizon, and authorized repayment/default history must be defined before training that model. A rating downgrade is a different event and must not be presented as loan non-repayment.

## Model A · Sovereign credit risk

The offline research target is the transition from zero to positive conventional
sovereign debt in default between consecutive years in the 2026 BoC–BoE
workbook. The experiment models eligible issuers with available WDI features
and explicit label coverage. Loan-level repayment performance requires a
loan-level outcome dataset.

## Model B · Twelve-month downgrade probability

Requires authorized rating event history, agency, issuer/instrument scope, currency basis, observation eligibility, censoring rules, event definition, and a precise twelve-month horizon. No labels or licensed rating history are supplied. An absent event record is not automatically a negative label.

## Required before training and serving

1. Confirm target, intended use, coverage, redistribution rights, and label completeness.
2. Establish historically known-at-time feature vintages. Current WDI downloads and response revision dates cannot establish original availability.
3. Define an immutable feature schema, units, missingness/lag policies, scaling, and reproducible snapshot references.
4. Train offline using chronological partitions and walk-forward backtests. Compare logistic regression with boosting; address country effects and imbalance without temporal leakage.
5. Report ROC-AUC, PR-AUC, precision/recall, thresholded confusion matrices, Brier score, calibration curves, baseline comparisons, and coverage/subgroup limitations. Do not fit calibration on the test period.
6. Store target/license definition, dataset snapshots, preprocessing, metrics, dependency versions, schema, artifact integrity, and reviewed limitations. Load only trusted artifacts, never user uploads.
7. Validate lightweight offline-loaded inference, invalid/stale/missing feature rejection, calibrated probabilities, and faithful attributions.

Optional dependencies are in `.[ml]`. The offline experiment uses
chronological train, validation, and test splits. Production validation
requires historical feature vintages, calibration, and artifact checks.
