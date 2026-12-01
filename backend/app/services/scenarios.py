"""Optional local scenario integration; importing the API needs no ML extras."""

from functools import lru_cache
from datetime import UTC, datetime
import json
import logging
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

from backend.app.core.config import get_settings
from backend.app.schemas.scenarios import ScenarioRequest, ScenarioResult, ScenarioStatus, TextEnhancedResult

logger = logging.getLogger("sovereign.scenarios")


@lru_cache(maxsize=1)
def _load_engine(model: str, digest: str, snapshot: str, bundle: str):
    from ml.scenarios import LocalScenarioEngine

    return LocalScenarioEngine(Path(model), digest, Path(snapshot), Path(bundle))


@lru_cache(maxsize=1)
def _text_engine(model: str, digest: str, corpus: str):
    from ml.text_enhanced import TextEnhancedScorer
    return TextEnhancedScorer(Path(model), digest, Path(corpus))


def text_prediction(result: ScenarioResult) -> TextEnhancedResult:
    settings = get_settings()
    values = (settings.scenario_text_model_file, settings.scenario_text_model_sha256,
              settings.scenario_text_corpus_file)
    if not all(values):
        return TextEnhancedResult(status="unavailable",
            message="A separate text-enhanced prediction model has not been configured. Retrieved report context does not change the structured model's score.")
    try:
        from backend.app.services.scenario_evidence import current_country_reports
        return _text_engine(*values).score(result, current_country_reports())
    except Exception as exc:
        logger.warning("text_scenario_failed type=%s", type(exc).__name__)
        return TextEnhancedResult(status="unavailable",
            message="The text-enhanced model or its matching historical corpus is unavailable or incompatible.")


def get_engine():
    settings = get_settings()
    configuration = (settings.scenario_model_file, settings.scenario_model_sha256,
                     settings.scenario_snapshot_file, settings.scenario_bundle_file)
    if not all(configuration):
        raise HTTPException(503, {
            "code": "SCENARIO_NOT_CONFIGURED",
            "message": "Configure a reviewed local model, its SHA-256, matching snapshot and prediction bundle.",
        })
    try:
        engine = _load_engine(*configuration)
    except Exception as exc:
        logger.warning("scenario_load_failed type=%s", type(exc).__name__)
        raise HTTPException(503, {
            "code": "SCENARIO_ARTIFACT_UNAVAILABLE",
            "message": "Local scenario artifacts or ML dependencies are unavailable or incompatible.",
        }) from None
    return engine


def scenario_status() -> ScenarioStatus:
    try:
        engine = get_engine()
    except HTTPException as exc:
        return ScenarioStatus(ready=False, message=exc.detail["message"])
    first = engine.bundle.predictions[0]
    return ScenarioStatus(
        ready=True, message="Conditional research model ready",
        model_version=engine.model_version, as_of_date=first.as_of_date,
        feature_year=first.feature_year, outcome_year=first.outcome_year,
        catalog_countries=len(engine.bundle.countries),
        scored_countries=sum(row.risk_score is not None for row in engine.bundle.predictions),
        fit_rows=engine.metadata.get("fit_rows"), fit_issuers=engine.metadata.get("fit_issuers"),
        run_label=get_settings().scenario_run_label,
    )


def country_profile(iso3: str):
    engine = get_engine()
    from ml.scenarios import ScenarioError
    try:
        return engine.profile(iso3)
    except ScenarioError as exc:
        raise HTTPException(exc.status_code, {"code": exc.code, "message": str(exc)}) from None


def run_scenario(request: ScenarioRequest) -> ScenarioResult:
    engine = get_engine()
    from ml.scenarios import ScenarioError

    try:
        result = engine.run(request)
    except ScenarioError as exc:
        raise HTTPException(exc.status_code, {"code": exc.code, "message": str(exc)}) from None
    except Exception as exc:
        logger.warning("scenario_inference_failed type=%s", type(exc).__name__)
        raise HTTPException(503, {
            "code": "SCENARIO_INFERENCE_FAILED", "message": "Local scenario inference failed.",
        }) from None
    from backend.app.services.scenario_evidence import retrieve_evidence
    evidence, evidence_status = retrieve_evidence(request, result.as_of_date)
    result = result.model_copy(update={
        "evidence": evidence, "evidence_status": evidence_status,
        "run_id": uuid4().hex, "generated_at": datetime.now(UTC),
        "text_enhanced": text_prediction(result),
    })
    directory = get_settings().scenario_runs_dir
    if directory:
        try:
            root = Path(directory)
            root.mkdir(parents=True, exist_ok=True)
            temporary = root / f"{result.run_id}.tmp"
            temporary.write_text(result.model_dump_json(indent=2), encoding="utf-8")
            temporary.replace(root / f"{result.run_id}.json")
        except OSError:
            raise HTTPException(503, {"code": "SCENARIO_SAVE_FAILED",
                "message": "Scenario computed, but its local audit record could not be saved."}) from None
    return result


def saved_run(run_id: str) -> ScenarioResult:
    directory = get_settings().scenario_runs_dir
    if not directory:
        raise HTTPException(404, "Local scenario history is not configured")
    path = Path(directory) / f"{run_id}.json"
    try:
        result = ScenarioResult.model_validate_json(path.read_bytes())
    except FileNotFoundError:
        raise HTTPException(404, "Scenario run was not found") from None
    except (OSError, ValueError):
        raise HTTPException(503, "Saved scenario is unavailable") from None
    if result.run_id != run_id:
        raise HTTPException(503, "Saved scenario identity is invalid")
    return result


def run_history(iso3: str | None) -> list[dict]:
    directory = get_settings().scenario_runs_dir
    if not directory:
        return []
    root = Path(directory)
    if not root.exists():
        return []
    entries = []
    try:
        # Only complete atomic records are visible; abandoned .tmp files are ignored.
        for path in root.glob("*.json"):
            try:
                record = ScenarioResult.model_validate_json(path.read_bytes()).model_dump(mode="json")
                if record.get("run_id") != path.stem or not record.get("generated_at"):
                    continue
                if iso3 and record.get("country_iso3") != iso3:
                    continue
                entries.append({key: record[key] for key in (
                    "run_id", "country_iso3", "generated_at", "baseline_probability",
                    "stressed_probability", "delta_percentage_points", "model_version", "presets",
                )})
            except (OSError, KeyError, ValueError):
                continue
    except OSError:
        raise HTTPException(503, "Local scenario history could not be read") from None
    return sorted(entries, key=lambda row: row["generated_at"], reverse=True)[:20]
