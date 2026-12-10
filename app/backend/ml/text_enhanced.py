"""A separately evaluated numerical + report-text default-onset research model.

TF-IDF learns its vocabulary only from training text. Both the numerical-only
comparator and combined model are evaluated on the same report-covered cohort.
No model result is claimed when a country lacks dated report text.
"""

import argparse
from datetime import date
import hashlib
import io
import json
from pathlib import Path
from app.paths import manifest_path
import warnings

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.exceptions import InconsistentVersionWarning
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

from backend.app.schemas.scenarios import ScenarioResult, TextEnhancedResult
from ml.default_training import TARGET, build_panel, metrics, read_default_labels, validation_threshold
from ml.features import FEATURES
from ml.scenarios import validate_snapshot

TEXT_POLICY_VERSION = "dated-country-report-v1"


def dated_reports(corpus: dict) -> list[dict]:
    reports = []
    seen = set()
    for row in corpus["reports"]:
        published = date.fromisoformat(row["document_date"])
        available = date.fromisoformat(row["available_date"])
        if available < published or len(row["text"].strip()) < 300:
            raise ValueError("Report availability or text is invalid")
        key = (row["country_iso3"], row["text_url"])
        if key not in seen:
            seen.add(key)
            reports.append(row)
    return sorted(reports, key=lambda row: (row["available_date"], row["text_url"]))


def latest_report(reports: list[dict], iso3: str, cutoff: date) -> dict | None:
    candidates = [row for row in reports if row["country_iso3"] == iso3
                  and date.fromisoformat(row["document_date"]) <= cutoff
                  and date.fromisoformat(row["available_date"]) <= cutoff
                  and date.fromisoformat(row["document_date"]).year >= cutoff.year - 2
                  and date.fromisoformat(row["available_date"]).year >= cutoff.year - 1]
    return max(candidates, key=lambda row: (row["document_date"], row["available_date"], row["text_url"])) if candidates else None


def report_panel(snapshot: Path, workbook: Path, reports: list[dict]) -> pd.DataFrame:
    rows, _ = build_panel(snapshot, read_default_labels(workbook))
    texts, source_dates = [], []
    for row in rows.itertuples():
        cutoff = date(int(row.outcome_year) - 1, 12, 31)
        report = latest_report(reports, row.iso3, cutoff)
        texts.append(report["text"] if report else None)
        source_dates.append(report["available_date"] if report else None)
    rows["report_text"] = texts
    rows["report_available_date"] = source_dates
    return rows.loc[rows["report_text"].notna()].copy()


def train_text_model(snapshot: Path, workbook: Path, corpus_path: Path, output: Path) -> Path:
    snapshot_data = json.loads(snapshot.read_bytes())
    manifest_sha256 = validate_snapshot(snapshot_data)
    corpus_bytes = corpus_path.read_bytes()
    reports = dated_reports(json.loads(corpus_bytes))
    rows = report_panel(snapshot, workbook, reports)
    splits = {"train": rows.loc[rows.outcome_year <= 2018],
              "validation": rows.loc[rows.outcome_year.between(2019, 2021)],
              "test": rows.loc[rows.outcome_year.between(2022, 2025)]}
    for name, part in splits.items():
        if len(part) < 10 or part[TARGET].nunique() != 2:
            raise ValueError(f"Text model {name} needs at least ten dated examples and both outcome classes; found {len(part)} rows / {int(part[TARGET].sum())} onsets")
    numeric = make_pipeline(SimpleImputer(strategy="median", add_indicator=True), RobustScaler())
    comparator = make_pipeline(clone(numeric), LogisticRegression(max_iter=2000, C=0.1))
    hybrid = make_pipeline(ColumnTransformer([
        ("numeric", numeric, FEATURES),
        ("text", TfidfVectorizer(max_features=2000, min_df=2, ngram_range=(1, 2),
                                 sublinear_tf=True, stop_words="english"), "report_text"),
    ]), LogisticRegression(max_iter=2000, C=0.1))
    columns = FEATURES + ["report_text"]
    evaluation = {}
    for name, estimator, inputs in (("numeric_same_cohort", comparator, FEATURES),
                                     ("numeric_plus_text", hybrid, columns)):
        estimator.fit(splits["train"][inputs], splits["train"][TARGET])
        validation = estimator.predict_proba(splits["validation"][inputs])[:, 1]
        threshold = validation_threshold(splits["validation"][TARGET], validation)
        evaluation[name] = {"validation": metrics(splits["validation"][TARGET], validation, threshold),
            "test": metrics(splits["test"][TARGET], estimator.predict_proba(splits["test"][inputs])[:, 1], threshold),
            "threshold_from_validation": threshold}
    # Refit only after preserving the earlier experiment's evaluation. Those test
    # metrics do not independently evaluate this full-history research artifact.
    eligible = rows.loc[rows.outcome_year <= 2025]
    fitted = clone(hybrid).fit(eligible[columns], eligible[TARGET])
    metadata = {
        "kind": "text_enhanced_research", "features": FEATURES,
        "text_policy_version": TEXT_POLICY_VERSION,
        "sklearn_version": sklearn.__version__, "dataset_version": snapshot_data["dataset_version"],
        "snapshot_manifest_sha256": manifest_sha256,
        "corpus_sha256": hashlib.sha256(corpus_bytes).hexdigest(),
        "fit_rows": len(eligible), "fit_issuers": int(eligible.iso3.nunique()),
        "fit_through_outcome_year": int(eligible.outcome_year.max()),
        "fit_onsets": int(eligible[TARGET].sum()), "report_count": len(reports),
        "splits": {name: {"rows": len(part), "onsets": int(part[TARGET].sum()),
                             "first_outcome_year": int(part.outcome_year.min()),
                             "last_outcome_year": int(part.outcome_year.max())} for name, part in splits.items()},
        "evaluation": evaluation,
        "limitations": [
            "Separate research model on the report-covered cohort; not a numerical adjustment to the structured model.",
            "Probabilities are uncalibrated. Report selection and sparse defaults can limit generalization.",
            "Historical disclosure dates are checked, but original publication text versions are not independently verified.",
            "Evaluation describes the earlier fit, not the full-history refit; this remains exploratory research.",
            "Text stays fixed during numeric shocks; causal economic feedback is not modeled.",
            f"The earlier fit had {int(splits['train'][TARGET].sum())} default onsets and the test had {int(splits['test'][TARGET].sum())}; event counts remain limited.",
        ],
    }
    text_test = evaluation["numeric_plus_text"]["test"]
    comparator_test = evaluation["numeric_same_cohort"]["test"]
    if text_test["brier_score"] >= comparator_test["brier_score"]:
        metadata["limitations"].append("The text model did not improve test Brier score over numerical logistic regression on the same cohort.")
    output.mkdir(parents=True, exist_ok=True)
    artifact = output / "text_enhanced_model.joblib"
    joblib.dump({"metadata": metadata, "estimator": fitted}, artifact)
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    (output / "text_metrics.json").write_text(json.dumps(metadata, indent=2, allow_nan=False) + "\n")
    (output / "text-run.json").write_text(json.dumps({
        "SCENARIO_TEXT_MODEL_FILE": manifest_path(artifact), "SCENARIO_TEXT_MODEL_SHA256": digest,
        "SCENARIO_TEXT_CORPUS_FILE": manifest_path(corpus_path),
    }, indent=2) + "\n")
    return artifact


class TextEnhancedScorer:
    def __init__(self, model_path: Path, digest: str, corpus_path: Path):
        payload = model_path.read_bytes()
        if len(digest) != 64 or hashlib.sha256(payload).hexdigest() != digest:
            raise ValueError("Text model digest mismatch")
        with warnings.catch_warnings():
            warnings.simplefilter("error", InconsistentVersionWarning)
            artifact = joblib.load(io.BytesIO(payload))
        self.metadata, self.estimator = artifact["metadata"], artifact["estimator"]
        corpus_bytes = corpus_path.read_bytes()
        if (self.metadata["kind"] != "text_enhanced_research"
                or self.metadata.get("text_policy_version") != TEXT_POLICY_VERSION
                or self.metadata["features"] != FEATURES
                or self.metadata["sklearn_version"] != sklearn.__version__
                or self.metadata["corpus_sha256"] != hashlib.sha256(corpus_bytes).hexdigest()
                or list(self.estimator.classes_) != [0, 1]):
            raise ValueError("Text model provenance or runtime mismatch")
        self.reports = dated_reports(json.loads(corpus_bytes))
        self.version = f"numeric-text-{digest[:16]}"

    def score(self, result: ScenarioResult, current_reports: list[dict] | None = None) -> TextEnhancedResult:
        if (self.metadata["dataset_version"] != result.dataset_version
                or self.metadata["snapshot_manifest_sha256"] != result.snapshot_manifest_sha256
                or self.metadata["fit_through_outcome_year"] >= result.as_of_date.year):
            raise ValueError("Text model does not match the scenario dataset or dates")
        report = latest_report(self.reports + (current_reports or []), result.country_iso3, result.as_of_date)
        if report is None:
            return TextEnhancedResult(status="unavailable", message="No sufficiently recent, dated country report is available to the text-enhanced model.")
        before = {feature.indicator_code: feature.baseline for feature in result.features}
        after = {feature.indicator_code: feature.stressed for feature in result.features}
        for row in (before, after):
            row["report_text"] = report["text"]
        frame = pd.DataFrame([before, after])
        frame[FEATURES] = frame[FEATURES].astype(float)
        probabilities = np.asarray(self.estimator.predict_proba(frame))
        if (probabilities.shape != (2, 2) or not np.isfinite(probabilities).all()
                or (probabilities < 0).any() or (probabilities > 1).any()
                or not np.allclose(probabilities.sum(axis=1), 1)):
            raise ValueError("Invalid text-enhanced model output")
        baseline, stressed = map(float, probabilities[:, 1])
        return TextEnhancedResult(status="available", message="Experimental numerical + TF-IDF report-text model; not production-calibrated",
            baseline_probability=baseline, stressed_probability=stressed,
            delta_percentage_points=(stressed - baseline) * 100, model_version=self.version,
            document_count=1, training_rows=self.metadata["fit_rows"],
            report_date=report["document_date"], report_url=report["pdf_url"],
            caveats=self.metadata["limitations"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--default-workbook", required=True, type=Path)
    parser.add_argument("--corpus", type=Path, default=Path("app/backend/data/scenario-corpus/reports.json"))
    parser.add_argument("--output", type=Path, default=Path("app/backend/ml/artifacts/local-simulator"))
    args = parser.parse_args()
    print(train_text_model(args.snapshot, args.default_workbook, args.corpus, args.output))


if __name__ == "__main__":
    main()
