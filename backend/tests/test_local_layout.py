"""Exercise relocation using isolated files, never actual datasets or models."""

import json

import pytest

from app.scripts.migrate_local_layout import migrate
from backend.app.core.config import Settings


def test_existing_run_moves_without_changing_artifacts_and_remains_restartable(tmp_path):
    raw = tmp_path / "data/raw/snapshot.json"
    raw.parent.mkdir(parents=True)
    raw.write_bytes(b"synthetic frozen snapshot")
    corpus = tmp_path / "data/scenario-corpus/reports.json"
    corpus.parent.mkdir()
    corpus.write_bytes(b"synthetic report corpus")
    output = tmp_path / "ml/artifacts/local-simulator"
    output.mkdir(parents=True)
    model = output / "model.joblib"
    model.write_bytes(b"synthetic artifact bytes, not executable")
    manifest = output / "local-run.json"
    original = {"SCENARIO_SNAPSHOT_FILE": str(raw), "SCENARIO_MODEL_FILE": str(model),
                "SCENARIO_MODEL_SHA256": "synthetic hash, must not be changed"}
    manifest.write_text(json.dumps(original))
    migrate(tmp_path)
    assert (tmp_path / "app/data/raw/snapshot.json").read_bytes() == b"synthetic frozen snapshot"
    assert (tmp_path / "app/data/scenario-corpus/reports.json").read_bytes() == b"synthetic report corpus"
    assert model.read_bytes() == b"synthetic artifact bytes, not executable"
    updated = json.loads(manifest.read_text())
    assert updated["SCENARIO_SNAPSHOT_FILE"] == "app/data/raw/snapshot.json"
    assert updated["SCENARIO_MODEL_FILE"] == "ml/artifacts/local-simulator/model.joblib"
    assert updated["SCENARIO_MODEL_SHA256"] == original["SCENARIO_MODEL_SHA256"]
    backups = list((tmp_path / "test_junk/local-artifacts/layout-manifests").glob("*local-run.json"))
    assert len(backups) == 1 and json.loads(backups[0].read_text()) == original
    assert migrate(tmp_path) == []


def test_conflicting_old_and_new_data_are_preserved_before_any_move(tmp_path):
    for directory in ("data", "app/data", "dist"):
        path = tmp_path / directory
        path.mkdir(parents=True)
        (path / "keep.txt").write_text(directory)
    with pytest.raises(ValueError, match="Neither was overwritten"):
        migrate(tmp_path)
    assert (tmp_path / "data/keep.txt").read_text() == "data"
    assert (tmp_path / "app/data/keep.txt").read_text() == "app/data"
    assert (tmp_path / "dist/keep.txt").read_text() == "dist"


def test_existing_env_data_settings_relocate_without_changing_external_locations(tmp_path):
    settings = Settings(raw_data_dir="data/raw", report_data_dir=tmp_path / "external-reports", _env_file=None)
    assert settings.raw_data_dir.as_posix() == "app/data/raw"
    assert settings.report_data_dir == tmp_path / "external-reports"


def test_git_move_leftovers_are_archived_without_becoming_importable_source(tmp_path):
    old = tmp_path / "scripts/__pycache__/old.pyc"
    old.parent.mkdir(parents=True)
    old.write_bytes(b"synthetic obsolete cache")
    migrate(tmp_path)
    assert not (tmp_path / "scripts").exists()
    assert (tmp_path / "test_junk/generated/legacy-scripts/__pycache__/old.pyc").read_bytes() == b"synthetic obsolete cache"
