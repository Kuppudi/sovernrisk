"""Citation diagnostics do not claim answer confidence or factual correctness."""

from datetime import date
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.app.api import vega_chat
from backend.app.services.vega_chat_quality import citation_diagnostics


def test_citation_reference_score_counts_occurrences_and_unknown_ids():
    result = citation_diagnostics("One [R1], two [r1], three [R2].", [{"id": "R1"}])
    assert result == {
        "confidence": None,
        "confidence_status": "not_calibrated",
        "citation_reference_score": 67,
        "citation_references": 3,
        "resolved_citation_references": 2,
    }


def test_no_inline_citations_has_no_score_even_with_sources():
    result = citation_diagnostics("A summary without citations", [{"id": "R1"}])
    assert result["citation_reference_score"] is None
    assert result["confidence"] is None


def test_duplicate_ids_are_not_resolved():
    result = citation_diagnostics("A claim [R1]", [{"id": "R1"}, {"id": "r1"}])
    assert result["citation_reference_score"] == 0


def test_chat_fallback_and_generated_results_include_diagnostics(monkeypatch, tmp_path):
    frontend = tmp_path / "frontend" / "dist"
    snapshot = frontend / "vega" / "risk.json"
    snapshot.parent.mkdir(parents=True)
    snapshot.write_text(json.dumps({
        "countries": [{"iso3": "TST", "country": "Test", "risk_score": 50}],
        "outlook_year": 2027, "edition_name": "Test", "assessed": 1,
    }), encoding="utf-8")
    evidence = tmp_path / "evidence.json"
    evidence.write_text('{"reports": []}', encoding="utf-8")
    monkeypatch.setattr(vega_chat, "get_settings", lambda: SimpleNamespace(
        frontend_dir=frontend, scenario_evidence_file=str(tmp_path / "missing.json")))
    monkeypatch.setattr(vega_chat, "EVIDENCE", evidence)
    monkeypatch.setattr(vega_chat, "generation_available", lambda: False)
    question = vega_chat.ChatQuestion(question="What is the risk score?")
    result = vega_chat.chat("TST", question)
    assert result["mode"] == "sources"
    assert result["quality"]["citation_reference_score"] == 100
    assert result["structured_evidence"]["facts"] == [
        {"field": "risk_score", "year": 2025, "value": 50,
         "unit": "out_of_100", "period_type": "relative debt pressure"},
    ]
    monkeypatch.setattr(vega_chat, "generation_available", lambda: True)
    monkeypatch.setattr(vega_chat, "generate_answer", lambda *args, **kwargs: "Generated [R1]")
    result = vega_chat.chat("TST", question)
    assert result["mode"] == "generated"
    assert result["quality"]["citation_references"] == 1
    assert result["quality"]["confidence"] is None
    assert "structured_evidence" not in result


def test_project_listing_without_inline_citations_has_no_score(monkeypatch, tmp_path):
    frontend = tmp_path / "dist"
    snapshot = frontend / "vega" / "risk.json"
    snapshot.parent.mkdir(parents=True)
    snapshot.write_text(json.dumps({"countries": [{"iso3": "TST", "country": "Test"}]}), encoding="utf-8")
    class Store:
        available = True
        def active_release(self):
            return SimpleNamespace(countries=["TST"], release_id="r")
        def list_operations(self, **kwargs):
            return []
        def list_reports(self, **kwargs):
            return []

    monkeypatch.setattr(vega_chat, "get_settings", lambda: SimpleNamespace(frontend_dir=frontend))
    monkeypatch.setattr(vega_chat, "VegaProjectStore", Store)
    result = vega_chat.chat("TST", vega_chat.ChatQuestion(question="List World Bank projects"))
    assert result["quality"]["citation_reference_score"] is None
    assert result["structured_evidence"]["operations"] == []
    assert result["structured_evidence"]["has_more"] is False


def test_operation_listing_detects_cap_and_assigns_unique_citations():
    class Store:
        def list_operations(self, **filters):
            assert filters == {"iso3": "VNM", "release_id": "current", "funder": "World Bank",
                               "active_only": True, "city": "Hanoi", "limit": vega_chat.OPERATION_LIMIT + 1}
            return [
                {"record_id": str(index), "source_id": f"P{index}", "iso3": "VNM", "funders": ["World Bank"],
                 "status": "Active", "record_type": "project", "title": f"Project {index}",
                 "description": "Water improvements near Hanoi", "source_url": f"https://example.org/P{index}"}
                for index in range(filters["limit"])
            ]

        def list_reports(self, **filters):
            return [{"operation_id": "0", "title": "First report", "source_url": "https://example.org/report"}]

    result = vega_chat._operation_response(Store(), "VNM", "Viet Nam", "current", "World Bank", True, "Hanoi")
    evidence = result["structured_evidence"]
    assert evidence["has_more"] is True
    assert "More matches are available" in result["answer"]
    assert len(evidence["operations"]) == vega_chat.OPERATION_LIMIT
    assert evidence["operations"][0]["city_evidence"] == "Water improvements near Hanoi"
    assert [row["id"] for row in result["sources"]][:3] == ["R1", "R2", "R3"]
    assert evidence["operations"][1]["citation"] == "R3"
    assert result["quality"]["citation_reference_score"] == 100


@pytest.fixture
def brazil_chat(monkeypatch, tmp_path):
    repo = Path(__file__).resolve().parents[3]
    monkeypatch.setattr(vega_chat, "get_settings", lambda: SimpleNamespace(
        frontend_dir=repo / "app/frontend/public", scenario_evidence_file=tmp_path / "missing.json"))
    monkeypatch.setattr(vega_chat, "date", SimpleNamespace(today=lambda: date(2026, 12, 16)))
    monkeypatch.setattr(vega_chat, "generation_available", lambda: False)

    def ask(question):
        return vega_chat.chat("BRA", vega_chat.ChatQuestion(question=question))

    return ask


def test_brazil_debt_drivers_cite_the_passage_explaining_rising_debt(brazil_chat):
    result = brazil_chat("According to the Brazil outlook, why is debt rising?")
    assert "high financing costs" in result["answer"]
    assert "a budget balance before interest that is too weak" in result["answer"]
    cited = result["sources"][1]
    assert cited["page"] == 2
    assert result["answer"].endswith(f"[{cited['id']}]")


def test_grant_amount_requires_relevant_evidence(brazil_chat, monkeypatch, tmp_path):
    evidence = tmp_path / "grant-evidence.json"
    evidence.write_text(json.dumps({"reports": [{
        "country_iso3": "BRA", "title": "Illustrative award register",
        "document_date": "2026-12-01", "available_date": "2026-12-01",
        "pdf_url": "https://example.org/grants.pdf",
        "chunks": [{"page": 1, "topics": "grant award",
                    "text": "The 2026 water grant was approved for $100,000."}],
    }]}), encoding="utf-8")
    monkeypatch.setattr(vega_chat, "EVIDENCE", evidence)
    matching = brazil_chat("What was the approved amount for the 2026 water grant?")
    assert "$100,000" in matching["answer"]
    assert matching["sources"][1]["url"].endswith("#page=1")

    unrelated = brazil_chat("What was the approved amount for the 2035 water grant?")
    assert "insufficient evidence" in unrelated["answer"]
    assert "$100,000" not in unrelated["answer"] and "% of GDP" not in unrelated["answer"]
    assert unrelated["sources"] == []
