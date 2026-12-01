"""Read locally prepared, page-preserving report context without SQL or an LLM."""

from collections import Counter
from datetime import date
import json
import math
from pathlib import Path

from backend.app.core.config import get_settings
from backend.app.schemas.scenarios import ScenarioEvidence, ScenarioRequest
from backend.app.services.debt_reports import official_pdf_url
from backend.app.services.report_rag import tokens


def current_country_reports() -> list[dict]:
    """Text-model inference may use prepared reports, never future documents."""
    configured = get_settings().scenario_evidence_file
    if not configured:
        return []
    try:
        index = json.loads(Path(configured).read_text(encoding="utf-8"))
        return [{"country_iso3": report["country_iso3"], "title": report["title"],
                 "document_date": report["document_date"],
                 "available_date": report.get("available_date", "9999-12-31"),
                 "text_url": official_pdf_url(report["pdf_url"]),
                 "pdf_url": official_pdf_url(report["pdf_url"]),
                 "text": " ".join(chunk["text"] for chunk in report["chunks"])}
                for report in index["reports"]]
    except (OSError, KeyError, TypeError, ValueError):
        return []


def retrieve_evidence(request: ScenarioRequest, as_of: date) -> tuple[list[ScenarioEvidence], str]:
    configured = get_settings().scenario_evidence_file
    if not configured:
        return [], "not_configured"
    try:
        path = Path(configured)
        if path.stat().st_size > 16 * 1024 * 1024:
            return [], "unavailable"
        index = json.loads(path.read_text(encoding="utf-8"))
        if index["schema_version"] != 1:
            return [], "unavailable"
        passages = []
        for report in index["reports"]:
            if report["country_iso3"] != request.country_iso3:
                continue
            published = date.fromisoformat(report["document_date"])
            available = date.fromisoformat(report.get("available_date", report["document_date"]))
            if published > as_of or available > as_of:
                continue
            url = official_pdf_url(report["pdf_url"])
            for chunk in report["chunks"]:
                passages.append((report, chunk, url))
        if not passages:
            return [], "no_country_reports"
        query = "sovereign debt fiscal refinancing reserves " + " ".join(request.presets)
        # The same BM25 scoring form as the existing SQL report retriever, scoped
        # to this country and only publications available by the scenario date.
        terms = set(tokens(query.replace("_", " ")))
        counts = [Counter(tokens(chunk["text"])) for _, chunk, _ in passages]
        average = sum(sum(count.values()) for count in counts) / len(counts)
        frequencies = {term: sum(term in count for count in counts) for term in terms}
        ranked = []
        for (report, chunk, url), count in zip(passages, counts):
            score = sum(
                math.log(1 + (len(counts) - frequencies[term] + 0.5) / (frequencies[term] + 0.5))
                * count[term] * 2.2 / (count[term] + 1.2 * (0.25 + 0.75 * sum(count.values()) / max(average, 1)))
                for term in terms & count.keys()
            )
            if score:
                ranked.append((score, report, chunk, url))
        ranked.sort(key=lambda row: (-row[0], row[1]["document_date"], row[2]["page"]))
        found, seen = [], set()
        for _, report, chunk, url in ranked:
            key = url
            if key in seen:
                continue
            seen.add(key)
            # Display a short, explicitly extractive passage rather than an
            # invented summary. PDF page numbers refer to physical PDF pages.
            words = chunk["text"].split()
            hit = next((i for i, word in enumerate(words) if set(tokens(word)) & terms), 0)
            start = max(0, hit - 8)
            snippet = ("…" if start else "") + " ".join(words[start:start + 24])
            if start + 24 < len(words):
                snippet += "…"
            found.append(ScenarioEvidence(
                country_iso3=request.country_iso3, title=report["title"],
                document_date=report["document_date"], page=chunk["page"], text=snippet,
                url=f"{url}#page={chunk['page']}", content_sha256=report["content_sha256"],
            ))
            if len(found) == 2:
                break
        return found, "retrieved" if found else "no_matches"
    except (OSError, KeyError, TypeError, ValueError):
        return [], "unavailable"
