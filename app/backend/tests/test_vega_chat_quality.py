"""Citation diagnostics do not claim answer confidence or factual correctness."""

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
    import json
    from types import SimpleNamespace
    from backend.app.api import vega_chat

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
    monkeypatch.setattr(vega_chat, "generation_available", lambda: True)
    monkeypatch.setattr(vega_chat, "generate_answer", lambda *args, **kwargs: "Generated [R1]")
    result = vega_chat.chat("TST", question)
    assert result["mode"] == "generated"
    assert result["quality"]["citation_references"] == 1
    assert result["quality"]["confidence"] is None


def test_project_listing_without_inline_citations_has_no_score(monkeypatch, tmp_path):
    import json
    from types import SimpleNamespace
    from backend.app.api import vega_chat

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