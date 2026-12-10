"""Preparation preserves local inputs and publishes no partial download."""

import json

import pytest

from ml.scenarios import content_hash
from ml.tests.test_default_training import write_workbook
from app.backend.scripts.prepare_scenario_inputs import prepare_inputs


def downloader(calls, fail=False):
    async def download(**options):
        calls.append(options)
        payload = {"manifest": {"start_year": options["start_year"], "end_year": options["end_year"], "observations": []}}
        payload["dataset_version"] = content_hash(payload["manifest"])
        options["snapshot_path"].write_text(json.dumps(payload))
        if fail:
            raise ValueError("Synthetic interrupted download")
        write_workbook(options["workbook_path"], [("AAA", 2010, 0), ("AAA", 2011, 10)])
    return download


def test_preparation_reuses_matching_files_and_rejects_changed_scope(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr("ml.azureml_run_default_training.download_inputs", downloader(calls))
    first = prepare_inputs(tmp_path, 1990, 2025)
    before = (tmp_path / "wdi-snapshot.json").read_bytes()
    second = prepare_inputs(tmp_path, 1990, 2025)
    assert len(calls) == 1
    assert first["dataset_version"] == second["dataset_version"]
    assert first["workbook_sha256"] == second["workbook_sha256"]
    with pytest.raises(ValueError, match="different years"):
        prepare_inputs(tmp_path, 1960, 2025)
    assert (tmp_path / "wdi-snapshot.json").read_bytes() == before


def test_failed_download_publishes_neither_input(tmp_path, monkeypatch):
    monkeypatch.setattr("ml.azureml_run_default_training.download_inputs", downloader([], fail=True))
    with pytest.raises(ValueError, match="interrupted"):
        prepare_inputs(tmp_path, 1990, 2025)
    assert not (tmp_path / "wdi-snapshot.json").exists()
    assert not (tmp_path / "inputs.json").exists()


def test_partial_existing_inputs_are_preserved(tmp_path, monkeypatch):
    path = tmp_path / "wdi-snapshot.json"
    path.write_text("Preserve existing user input")
    monkeypatch.setattr("ml.azureml_run_default_training.download_inputs", lambda **kwargs: pytest.fail("Unexpected download"))
    with pytest.raises(ValueError, match="Only one input"):
        prepare_inputs(tmp_path, 1990, 2025)
    assert path.read_text() == "Preserve existing user input"
