"""Prepare or serve an isolated local research simulator; never deploy or use SQL."""

import argparse
from datetime import date
import hashlib
import json
import os
from pathlib import Path

from app.paths import ROOT, DATA, manifest_path, resolve_run_path


def write_manifest(output: Path, snapshot: Path) -> Path:
    """Only call for the trusted artifacts just produced by our local trainer."""
    from ml.scenarios import LocalScenarioEngine

    model = output / "latest_research_model.joblib"
    bundle = output / "frontend_predictions.json"
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    LocalScenarioEngine(model, digest, snapshot, bundle)
    path = output / "local-run.json"
    path.write_text(json.dumps({
        "SCENARIO_MODEL_FILE": manifest_path(model), "SCENARIO_MODEL_SHA256": digest,
        "SCENARIO_SNAPSHOT_FILE": manifest_path(snapshot),
        "SCENARIO_BUNDLE_FILE": manifest_path(bundle),
        "SCENARIO_RUN_LABEL": "Separate local research run",
    }, indent=2) + "\n", encoding="utf-8")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "app/ml/artifacts/local-simulator")
    parser.add_argument("--train", action="store_true", help="Explicitly train a separate local research run")
    parser.add_argument("--train-text", action="store_true", help="Explicitly train the separate report-text research model")
    parser.add_argument("--corpus", type=Path, default=ROOT / "app/data/scenario-corpus/reports.json")
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--default-workbook", type=Path)
    parser.add_argument("--as-of-date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--evidence", type=Path, default=ROOT / "app/data/scenario-evidence/index.json")
    parser.add_argument("--runs", type=Path, default=ROOT / "app/data/scenario-runs")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-serve", action="store_true", help="Train and save artifacts, then exit")
    parser.add_argument("--reload", action="store_true", help="Reload API source during local development")
    args = parser.parse_args()
    if args.no_serve and not (args.train or args.train_text):
        parser.error("--no-serve requires --train or --train-text")
    if not args.no_serve and not (ROOT / "app/frontend/dist/index.html").is_file():
        parser.error("Build the frontend first: npm --prefix app/frontend run build")
    prepared = DATA / "raw/local-simulator"
    if args.snapshot is None:
        candidate = prepared / "wdi-snapshot.json"
        previous = args.output / "local-run.json"
        if candidate.is_file():
            args.snapshot = candidate
        elif previous.is_file():
            args.snapshot = resolve_run_path(json.loads(previous.read_text(encoding="utf-8"))["SCENARIO_SNAPSHOT_FILE"])
    if args.default_workbook is None:
        candidate = prepared / "BoC-BoE-Database-2026.xlsx"
        args.default_workbook = candidate if candidate.is_file() else DATA / "raw/global-default/BoC-BoE-Database-2026.xlsx"
    if args.train:
        if args.snapshot is None or not args.snapshot.is_file() or not args.default_workbook.is_file():
            parser.error("Training requires an existing real WDI snapshot and label workbook")
        if args.output.resolve() == (ROOT / "app/ml/artifacts/default-onset").resolve():
            parser.error("Use a separate output directory to preserve the existing training artifacts")
        from ml.default_training import save_run, train
        from ml.latest_estimates import latest_estimates
        report, estimator, predictions = train(args.snapshot, args.default_workbook)
        save_run(args.output, report, estimator, predictions)
        latest_estimates(args.snapshot, args.default_workbook, report, estimator,
                         args.output, args.as_of_date)
        write_manifest(args.output, args.snapshot)
    if args.train_text:
        if args.snapshot is None or not args.snapshot.is_file() or not args.corpus.is_file() or not args.default_workbook.is_file():
            parser.error("Text training requires a snapshot, label workbook and dated corpus. Run npm run prepare first.")
        from ml.text_enhanced import train_text_model
        train_text_model(args.snapshot, args.default_workbook, args.corpus, args.output)
    if args.no_serve:
        print(f"Training complete. Artifacts: {args.output.resolve()}. Start with npm start.", flush=True)
        return
    path = args.output / "local-run.json"
    if not path.is_file():
        parser.error("No prepared local run. Run npm run prepare, then npm run train; or supply a prepared --output")
    configuration = json.loads(path.read_text(encoding="utf-8"))
    keys = ("SCENARIO_MODEL_FILE", "SCENARIO_MODEL_SHA256", "SCENARIO_SNAPSHOT_FILE",
            "SCENARIO_BUNDLE_FILE", "SCENARIO_RUN_LABEL")
    os.environ.update({key: str(resolve_run_path(configuration[key])) if key.endswith("_FILE") else configuration[key] for key in keys})
    text_manifest = args.output / "text-run.json"
    if text_manifest.is_file():
        text_configuration = json.loads(text_manifest.read_text(encoding="utf-8"))
        for key in ("SCENARIO_TEXT_MODEL_FILE", "SCENARIO_TEXT_MODEL_SHA256", "SCENARIO_TEXT_CORPUS_FILE"):
            os.environ[key] = str(resolve_run_path(text_configuration[key])) if key.endswith("_FILE") else text_configuration[key]
    os.environ["SCENARIO_EVIDENCE_FILE"] = str(args.evidence.resolve())
    os.environ["SCENARIO_RUNS_DIR"] = str(args.runs.resolve())
    # The local map/card uses this same local run, keeping its baseline consistent
    # with the simulator. The tracked Windows bundle is never overwritten.
    os.environ["PREDICTIONS_FILE"] = os.environ["SCENARIO_BUNDLE_FILE"]
    os.environ["FRONTEND_DIR"] = str(ROOT / "app/frontend/dist")
    from backend.app.core.config import get_settings
    get_settings.cache_clear()
    from backend.app.services.scenarios import get_engine
    engine = get_engine()
    print(f"Local research simulator: http://127.0.0.1:{args.port}/simulator", flush=True)
    print(f"Model: {engine.model_version}; fit rows: {engine.metadata.get('fit_rows')}; "
          f"reference year: {engine.feature_year}; outcome year: {engine.metadata['outcome_year']}", flush=True)
    import uvicorn
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=args.port,
                reload=args.reload, reload_dirs=[str(ROOT / folder) for folder in ("app/backend", "app/ml", "app/scripts")] if args.reload else None,
                reload_excludes=[".venv/*", "artifacts/*", ".pytest_cache/*", ".build/*"] if args.reload else None)


if __name__ == "__main__":
    main()
