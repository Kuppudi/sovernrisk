"""Synthetic dated text and labels only; no report downloads or real PD claims."""

from datetime import date
import hashlib
import json

import pytest

from ml.scenarios import content_hash
from ml.text_enhanced import dated_reports, latest_report, report_panel, train_text_model, TextEnhancedScorer
from ml.tests.test_default_training import write_workbook
from ml.features import FEATURES


def test_disclosure_date_and_recency_control_report_availability():
    row = dict(country_iso3="AAA", document_date="2019-01-01", available_date="2021-03-01",
               text_url="synthetic", text="Synthetic debt and growth conditions. " * 20)
    reports = dated_reports({"reports": [row]})
    assert latest_report(reports, "AAA", date(2020, 12, 31)) is None
    assert latest_report(reports, "BBB", date(2021, 12, 31)) is None
    assert latest_report(reports, "AAA", date(2021, 12, 31)) == row
    assert latest_report(reports, "AAA", date(2023, 12, 31)) is None
    newer = {**row, "document_date": "2021-01-01", "available_date": "2021-01-02", "text_url": "newer"}
    assert latest_report(reports + [newer], "AAA", date(2021, 12, 31)) == newer
    ancient = {**row, "document_date": "2000-01-01"}
    assert latest_report([ancient], "AAA", date(2021, 12, 31)) is None
    with pytest.raises(ValueError):
        dated_reports({"reports": [{**row, "available_date": "2018-01-01"}]})


def test_text_training_evaluates_matched_cohort_and_checks_artifact_integrity(tmp_path):
    countries = [f"AA{letter}" for letter in "ABCDEFGHIJKL"]
    observations, labels, reports = [], [], []
    for index, code in enumerate(countries):
        for year in range(1990, 2026):
            labels.append((code, year, 10 if (year + index) % 7 == 0 else 0))
            for column, feature in enumerate(FEATURES):
                observations.append(dict(country_iso3=code, indicator_code=feature,
                    observation_date=f"{year}-01-01", value=(year - 1990) / 10 + index + column))
            if year >= 2010:
                reports.append(dict(country_iso3=code, document_date=f"{year}-05-01",
                    available_date=f"{year}-06-01", text_url=f"synthetic-{code}-{year}", pdf_url="https://documents1.worldbank.org/synthetic.pdf",
                    text=("Synthetic report on growth fiscal conditions refinancing debt reserves. " * 10)
                         + ("Improving activity. " if index % 2 else "Financing pressure. ") * 10))
    snapshot = {"manifest": {"observations": observations}}
    snapshot["dataset_version"] = content_hash(snapshot["manifest"])
    snapshot_path = tmp_path / "snapshot.json"
    snapshot_path.write_text(json.dumps(snapshot))
    workbook = tmp_path / "labels.xlsx"
    write_workbook(workbook, labels)
    corpus = tmp_path / "corpus.json"
    corpus.write_text(json.dumps({"reports": reports}))
    panel = report_panel(snapshot_path, workbook, dated_reports({"reports": reports}))
    assert all(date.fromisoformat(row.report_available_date).year < row.outcome_year for row in panel.itertuples())
    path = train_text_model(snapshot_path, workbook, corpus, tmp_path / "output")
    metadata = json.loads((tmp_path / "output/text_metrics.json").read_text())
    assert set(metadata["evaluation"]) == {"numeric_same_cohort", "numeric_plus_text"}
    assert metadata["splits"]["train"]["last_outcome_year"] <= 2018
    assert metadata["splits"]["test"]["first_outcome_year"] >= 2022
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    scorer = TextEnhancedScorer(path, digest, corpus)
    assert scorer.metadata["fit_rows"] == len(panel)
    with pytest.raises(ValueError, match="digest"):
        TextEnhancedScorer(path, "0" * 64, corpus)
    corpus.write_text('{"reports": []}')
    with pytest.raises(ValueError, match="provenance"):
        TextEnhancedScorer(path, digest, corpus)
