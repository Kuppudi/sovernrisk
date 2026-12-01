"""Country/date-scoped report context, using explicitly synthetic passages."""

import json
from datetime import date

from backend.app.core.config import get_settings
from backend.app.schemas.scenarios import ScenarioRequest
from backend.app.services.scenario_evidence import retrieve_evidence


def test_evidence_preserves_country_dates_pages_and_safe_official_links(tmp_path, monkeypatch):
    source = tmp_path / "index.json"
    reports = []
    for country, published, host in (("IND", "2025-01-01", "documents1.worldbank.org"),
                                     ("KEN", "2025-01-01", "documents1.worldbank.org"),
                                     ("IND", "2027-01-01", "documents1.worldbank.org")):
        reports.append({"country_iso3": country, "document_date": published, "title": "Synthetic report",
                        "pdf_url": f"https://{host}/curated/en/123/pdf/synthetic.pdf", "content_sha256": "a" * 64,
                        "chunks": [{"page": 7, "text": "Synthetic fiscal debt refinancing pressure. " * 80}]})
    source.write_text(json.dumps({"schema_version": 1, "reports": reports}))
    monkeypatch.setattr(get_settings(), "scenario_evidence_file", str(source))
    evidence, status = retrieve_evidence(ScenarioRequest(country_iso3="IND", presets=["growth_slowdown"]), date(2026, 12, 1))
    assert status == "retrieved" and len(evidence) == 1
    assert evidence[0].page == 7 and evidence[0].country_iso3 == "IND"
    assert evidence[0].url.endswith("#page=7")
    assert len(evidence[0].text.split()) <= 24
    source.write_text('{"broken":true}')
    assert retrieve_evidence(ScenarioRequest(country_iso3="IND", presets=["growth_slowdown"]), date(2026, 12, 1)) == ([], "unavailable")


def test_external_report_host_is_not_rendered(tmp_path, monkeypatch):
    source = tmp_path / "index.json"
    source.write_text(json.dumps({"schema_version": 1, "reports": [{"country_iso3": "IND",
        "document_date": "2025-01-01", "pdf_url": "https://untrusted.example/report.pdf", "chunks": []}]}))
    monkeypatch.setattr(get_settings(), "scenario_evidence_file", str(source))
    assert retrieve_evidence(ScenarioRequest(country_iso3="IND", presets=["growth_slowdown"]), date(2026, 12, 1)) == ([], "unavailable")
