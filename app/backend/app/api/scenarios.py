"""One-country scenario endpoints, independent of SQL and cloud services."""

from fastapi import APIRouter, Path, Query
from fastapi.responses import Response

from backend.app.schemas.api import ISO3, CountryOut, IndicatorOut, MapCountryOut, MapDataOut
from backend.app.schemas.scenarios import (PRESETS, CountryScenarioProfile, ScenarioRequest,
                                          ScenarioResult, ScenarioStatus, ShockPreset)
from backend.app.services.scenarios import (country_profile, get_engine, run_history,
                                          run_scenario, saved_run, scenario_status)

router = APIRouter(prefix="/api/scenarios", tags=["Scenarios"])


@router.get("/presets", response_model=list[ShockPreset])
def presets():
    return PRESETS


@router.get("/status", response_model=ScenarioStatus)
def status():
    return scenario_status()


@router.get("/countries", response_model=list[CountryOut])
def countries():
    return sorted(get_engine().bundle.countries, key=lambda country: country.name)


@router.get("/map", response_model=MapDataOut)
def frozen_map(indicator: str = Query("default-risk", pattern=r"^(default-risk|NY\.GDP\.MKTP\.KD\.ZG)$")):
    engine = get_engine()
    risk = indicator == "default-risk"
    first = engine.bundle.predictions[0]
    year = first.outcome_year if risk else first.feature_year
    values = []
    for country in engine.bundle.countries:
        row = engine.rows[country.iso3]
        if risk:
            value, source_year = row.risk_score, year
        else:
            feature = engine.profile(country.iso3).features[0]
            value, source_year = feature.baseline, feature.source_year
        values.append(MapCountryOut(**country.model_dump(), value=value,
            observation_year=source_year if value is not None else None,
            retrieved_at=engine.bundle.generated_at if value is not None else None,
            dataset_version=engine.bundle.dataset_version if value is not None else None))
    return MapDataOut(indicator=IndicatorOut(code=indicator,
        name="Default-onset research estimate" if risk else "GDP growth",
        category="risk" if risk else "Economic", source_id=0,
        unit="Probability" if risk else "% annual growth",
        definition="Frozen inputs and estimates from the configured research run."),
        year=year, available_years=[year], countries=values, research_only=True,
        research_kind="latest_research", source_name="Frozen World Bank research snapshot", source_url="")


@router.get("/countries/{iso3}", response_model=CountryScenarioProfile)
def profile(iso3: ISO3):
    return country_profile(iso3)


@router.get("/history")
def history(country: str | None = Query(None, pattern=r"^[A-Z]{3}$")):
    return run_history(country)


@router.get("/runs/{run_id}", response_model=ScenarioResult)
def stored_run(run_id: str = Path(pattern=r"^[a-f0-9]{32}$")):
    return saved_run(run_id)


@router.get("/runs/{run_id}/export")
def export_run(run_id: str = Path(pattern=r"^[a-f0-9]{32}$")):
    result = saved_run(run_id)
    return Response(result.model_dump_json(indent=2), media_type="application/json", headers={
        "Content-Disposition": f'attachment; filename="{result.country_iso3}-scenario-{run_id}.json"',
        "Cache-Control": "no-store",
    })


@router.post("", response_model=ScenarioResult)
def simulate(body: ScenarioRequest):
    return run_scenario(body)
