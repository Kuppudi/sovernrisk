"""Prepare or serve an isolated local research simulator; never deploy or use SQL."""

import argparse
from datetime import date
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def write_manifest(output: Path, snapshot: Path) -> Path:
    """Only call for the trusted artifacts just produced by our local trainer."""
    from ml.scenarios import LocalScenarioEngine

    model = output / "latest_research_model.joblib"
    bundle = output / "frontend_predictions.json"
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    LocalScenarioEngine(model, digest, snapshot, bundle)
    path = output / "local-run.json"
    path.write_text(json.dumps({
        "SCENARIO_MODEL_FILE": str(model.resolve()), "SCENARIO_MODEL_SHA256": digest,
        "SCENARIO_SNAPSHOT_FILE": str(snapshot.resolve()),
        "SCENARIO_BUNDLE_FILE": str(bundle.resolve()),
        "SCENARIO_RUN_LABEL": "Separate local research run",
    }, indent=2) + "\n", encoding="utf-8")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "ml/artifacts/local-simulator")
    parser.add_argument("--train", action="store_true", help="Explicitly train a separate local research run")
    parser.add_argument("--train-text", action="store_true", help="Explicitly train the separate report-text research model")
    parser.add_argument("--corpus", type=Path, default=ROOT / "data/scenario-corpus/reports.json")
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--default-workbook", type=Path,
                        default=ROOT / "data/raw/global-default/BoC-BoE-Database-2026.xlsx")
    parser.add_argument("--as-of-date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--evidence", type=Path, default=ROOT / "data/scenario-evidence/index.json")
    parser.add_argument("--runs", type=Path, default=ROOT / "data/scenario-runs")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if not (ROOT / "frontend/dist/index.html").is_file():
        parser.error("Build the frontend first: npm --prefix frontend run build")
    if args.train:
        if args.snapshot is None or not args.snapshot.is_file() or not args.default_workbook.is_file():
            parser.error("Training requires an existing real WDI snapshot and label workbook")
        if args.output.resolve() == (ROOT / "ml/artifacts/default-onset").resolve():
            parser.error("Use a separate output directory to preserve the existing training artifacts")
        from ml.default_training import save_run, train
        from ml.latest_estimates import latest_estimates
        report, estimator, predictions = train(args.snapshot, args.default_workbook)
        save_run(args.output, report, estimator, predictions)
        latest_estimates(args.snapshot, args.default_workbook, report, estimator,
                         args.output, args.as_of_date)
        write_manifest(args.output, args.snapshot)
    if args.train_text:
        if args.snapshot is None or not args.snapshot.is_file() or not args.corpus.is_file():
            parser.error("Text training requires --snapshot and an existing dated --corpus")
        from ml.text_enhanced import train_text_model
        train_text_model(args.snapshot, args.default_workbook, args.corpus, args.output)
    path = args.output / "local-run.json"
    if not path.is_file():
        parser.error("No prepared local run. Use --train --snapshot PATH, or supply an already prepared --output")
    configuration = json.loads(path.read_text(encoding="utf-8"))
    keys = ("SCENARIO_MODEL_FILE", "SCENARIO_MODEL_SHA256", "SCENARIO_SNAPSHOT_FILE",
            "SCENARIO_BUNDLE_FILE", "SCENARIO_RUN_LABEL")
    os.environ.update({key: configuration[key] for key in keys})
    text_manifest = args.output / "text-run.json"
    if text_manifest.is_file():
        text_configuration = json.loads(text_manifest.read_text(encoding="utf-8"))
        for key in ("SCENARIO_TEXT_MODEL_FILE", "SCENARIO_TEXT_MODEL_SHA256", "SCENARIO_TEXT_CORPUS_FILE"):
            os.environ[key] = text_configuration[key]
    os.environ["SCENARIO_EVIDENCE_FILE"] = str(args.evidence.resolve())
    os.environ["SCENARIO_RUNS_DIR"] = str(args.runs.resolve())
    # The local map/card uses this same local run, keeping its baseline consistent
    # with the simulator. The tracked Windows bundle is never overwritten.
    os.environ["PREDICTIONS_FILE"] = configuration["SCENARIO_BUNDLE_FILE"]
    os.environ["FRONTEND_DIR"] = str(ROOT / "frontend/dist")
    from backend.app.core.config import get_settings
    get_settings.cache_clear()
    from backend.app.services.scenarios import get_engine
    engine = get_engine()
    print(f"Local research simulator: http://127.0.0.1:{args.port}/simulator", flush=True)
    print(f"Model: {engine.model_version}; fit rows: {engine.metadata.get('fit_rows')}; "
          f"reference year: {engine.feature_year}; outcome year: {engine.metadata['outcome_year']}", flush=True)
    import uvicorn
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
