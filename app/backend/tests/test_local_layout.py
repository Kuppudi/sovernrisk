"""Exercise relocation using isolated files, never actual datasets or models."""

import json
import sqlite3
from contextlib import closing

import pytest

from app.backend.scripts.migrate_local_layout import migrate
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
    assert (tmp_path / "app/backend/data/raw/snapshot.json").read_bytes() == b"synthetic frozen snapshot"
    assert (tmp_path / "app/backend/data/scenario-corpus/reports.json").read_bytes() == b"synthetic report corpus"
    output = tmp_path / "app/backend/ml/artifacts/local-simulator"
    model = output / model.name
    manifest = output / manifest.name
    assert model.read_bytes() == b"synthetic artifact bytes, not executable"
    updated = json.loads(manifest.read_text())
    assert updated["SCENARIO_SNAPSHOT_FILE"] == "app/backend/data/raw/snapshot.json"
    assert updated["SCENARIO_MODEL_FILE"] == "app/backend/ml/artifacts/local-simulator/model.joblib"
    assert updated["SCENARIO_MODEL_SHA256"] == original["SCENARIO_MODEL_SHA256"]
    backups = list((tmp_path / "app/backend/.local-archive/local-artifacts/layout-manifests").glob("*local-run.json"))
    assert len(backups) == 1 and json.loads(backups[0].read_text()) == original
    assert migrate(tmp_path) == []


def test_conflicting_old_and_new_data_are_preserved_before_any_move(tmp_path):
    for directory in ("data", "app/backend/data", "dist"):
        path = tmp_path / directory
        path.mkdir(parents=True)
        (path / "keep.txt").write_text(directory)
    with pytest.raises(ValueError, match="Neither was overwritten"):
        migrate(tmp_path)
    assert (tmp_path / "data/keep.txt").read_text() == "data"
    assert (tmp_path / "app/backend/data/keep.txt").read_text() == "app/backend/data"
    assert (tmp_path / "dist/keep.txt").read_text() == "dist"


def test_existing_env_data_settings_relocate_without_changing_external_locations(tmp_path):
    settings = Settings(raw_data_dir="data/raw", report_data_dir=tmp_path / "external-reports", _env_file=None)
    assert settings.raw_data_dir.as_posix() == "app/backend/data/raw"
    assert settings.report_data_dir == tmp_path / "external-reports"


def test_git_move_leftovers_are_archived_without_becoming_importable_source(tmp_path):
    old = tmp_path / "scripts/__pycache__/old.pyc"
    old.parent.mkdir(parents=True)
    old.write_bytes(b"synthetic obsolete cache")
    migrate(tmp_path)
    assert not (tmp_path / "scripts").exists()
    assert (tmp_path / "app/backend/.local-archive/generated/legacy-scripts/__pycache__/old.pyc").read_bytes() == b"synthetic obsolete cache"


def test_windows_pull_leftovers_are_preserved_and_only_requested_folders_remain(tmp_path):
    allowed = {".github", "docs", "app"}
    for name in allowed | {".venv", ".deployvenv", ".pytest_cache", "dist", "ingestion", "scripts", "sovereign_risk_platform.egg-info"}:
        (tmp_path / name).mkdir()
    old_archive = tmp_path / "test_junk/old-notes.txt"
    old_archive.parent.mkdir()
    old_archive.write_text("archived notes")
    old = tmp_path / "data/raw/old.json"
    old.parent.mkdir(parents=True)
    old.write_bytes(b"synthetic older input")
    current = tmp_path / "app/backend/data/raw/current.json"
    current.parent.mkdir(parents=True)
    current.write_bytes(b"synthetic current input")
    existing_archive = tmp_path / "app/backend/.local-archive/generated/dist/keep.txt"
    existing_archive.parent.mkdir(parents=True)
    existing_archive.write_text("previous archive")
    (tmp_path / "dist/new.txt").write_text("new leftover")
    exports = ["frontend_predictions.json", "reports-from-wbg.txt", "wbgpoc-cosmosdb_wbg-reports.txt", "wbgpoc-cosmosdb_wgi_wdi_risk_scores"]
    for name in exports:
        (tmp_path / name).write_bytes(b"synthetic export")
    reviewed = tmp_path / "app/backend/deploy/frontend_predictions.json"
    reviewed.parent.mkdir()
    reviewed.write_bytes(b"reviewed deployment file must stay unchanged")
    with closing(sqlite3.connect(tmp_path / "sovereign_risk.db")) as database:
        database.execute("CREATE TABLE preserved (value TEXT)")
        database.execute("INSERT INTO preserved VALUES ('synthetic record')")
        database.commit()
    migrate(tmp_path, archive_environment=True)
    assert {p.name for p in tmp_path.iterdir() if p.is_dir()} == allowed
    assert (tmp_path / "app/backend/data/raw/old.json").read_bytes() == b"synthetic older input"
    assert current.read_bytes() == b"synthetic current input"
    assert (tmp_path / "app/backend/.local-archive/generated/legacy-test_junk/old-notes.txt").read_text() == "archived notes"
    assert existing_archive.read_text() == "previous archive"
    assert (tmp_path / "app/backend/.local-archive/generated/dist.2/new.txt").read_text() == "new leftover"
    for name in exports:
        assert (tmp_path / "app/backend/.local-archive/local-artifacts/root-exports" / name).read_bytes() == b"synthetic export"
    assert reviewed.read_bytes() == b"reviewed deployment file must stay unchanged"
    with closing(sqlite3.connect(tmp_path / "app/backend/data/databases/sovereign_risk.db")) as database:
        assert database.execute("SELECT value FROM preserved").fetchone() == ("synthetic record",)
    assert migrate(tmp_path, archive_environment=True) == []


def test_identical_duplicate_inputs_are_archived_instead_of_overwritten(tmp_path):
    for name in ["data/raw/snapshot.json", "app/data/raw/snapshot.json", "app/backend/data/raw/snapshot.json"]:
        p = tmp_path / name
        p.parent.mkdir(parents=True)
        p.write_bytes(b"same frozen snapshot")
    migrate(tmp_path)
    assert not (tmp_path / "data").exists()
    assert (tmp_path / "app/backend/data/raw/snapshot.json").read_bytes() == b"same frozen snapshot"
    assert (tmp_path / "app/backend/.local-archive/local-data/duplicate-inputs/data/raw/snapshot.json").read_bytes() == b"same frozen snapshot"
    assert (tmp_path / "app/backend/.local-archive/local-data/duplicate-inputs/app/data/raw/snapshot.json").read_bytes() == b"same frozen snapshot"


def test_active_deploy_environment_blocks_cleanup_before_any_move(tmp_path, monkeypatch):
    (tmp_path / ".deployvenv").mkdir()
    (tmp_path / "data").mkdir()
    monkeypatch.setenv("VIRTUAL_ENV", str(tmp_path / ".deployvenv"))
    with pytest.raises(ValueError, match="deactivate"):
        migrate(tmp_path, archive_environment=True)
    assert (tmp_path / ".deployvenv").exists() and (tmp_path / "data").exists()


def test_database_sidecars_block_moves_and_legacy_database_urls_follow_new_paths(tmp_path):
    (tmp_path / "sovereign_risk.db").write_bytes(b"synthetic database")
    (tmp_path / "sovereign_risk.db-wal").write_bytes(b"synthetic uncheckpointed WAL")
    with pytest.raises(ValueError, match="sidecars"):
        migrate(tmp_path)
    assert (tmp_path / "sovereign_risk.db-wal").read_bytes() == b"synthetic uncheckpointed WAL"
    for before, after in [
        ("sqlite:///sovereign_risk.db", "sqlite:///app/backend/data/databases/sovereign_risk.db"),
        ("sqlite:///data/research.db", "sqlite:///app/backend/data/research.db"),
        ("sqlite://", "sqlite://"),
        ("sqlite:///:memory:", "sqlite:///:memory:"),
        (f"sqlite:///{tmp_path}/outside.db", f"sqlite:///{tmp_path}/outside.db"),
    ]:
        assert Settings(database_url=before, _env_file=None).database_url == after
