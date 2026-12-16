#!/usr/bin/env python3
"""Run draft, deterministic checks against a running VEGA country-chat API."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CASES = Path(__file__).with_name("cases.json")
SNAPSHOT_PATH = "app/frontend/public/vega/risk.json"
MPO_URL = "https://data360.worldbank.org/en/dataset/WB_MPO"
SNAPSHOT_FIELDS = {
    "government_debt_pct_gdp": ("profile_year", "percent_of_gdp", "historical"),
    "baseline": ("outlook_year", "percent_of_gdp", "World Bank projection"),
    "risk_score": ("profile_year", "out_of_100", "relative debt pressure"),
}
CITATION = re.compile(r"\[(R\d+)\]", re.IGNORECASE)
SOURCE_ID = re.compile(r"R\d+", re.IGNORECASE)
FLAGS = re.IGNORECASE | re.DOTALL


def load_cases(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not data.get("provenance") or not data.get("cases"):
        raise ValueError("Invalid case file: expected schema version 1, provenance, and cases")
    ids = set()
    for item in data["provenance"]:
        if not re.fullmatch(r"[a-fA-F0-9]{64}", item["sha256"]):
            raise ValueError("Invalid provenance SHA256")
        path = (ROOT / item["path"]).resolve()
        if not path.is_relative_to(ROOT):
            raise ValueError("Provenance path must be inside the repository")
    for case in data["cases"]:
        if case["id"] in ids or not re.fullmatch(r"[A-Z]{3}", case["country"]):
            raise ValueError("Case IDs must be unique and countries must be ISO3 uppercase")
        ids.add(case["id"])
        if not 5 <= len(case["question"]) <= 1000:
            raise ValueError("Case question length must be 5 to 1000 characters")
        if not isinstance(case["citation_required"], bool) or not case["must_have"]:
            raise ValueError("Cases require citation_required and at least one must-have")
        for rule in case["must_have"] + case["must_not_have"]:
            if not rule["patterns"] or not rule["description"]:
                raise ValueError("Rules require a description and at least one pattern")
            for pattern in rule["patterns"]:
                re.compile(pattern, FLAGS)
        if any(not rule.get("source") for rule in case["must_have"]):
            raise ValueError("Must-have rules require a reference source")
        if "snapshot_field" in case and (
            case["snapshot_field"] not in SNAPSHOT_FIELDS
            or not any(item["path"] == SNAPSHOT_PATH for item in data["provenance"])
        ):
            raise ValueError("A supported snapshot field and snapshot fingerprint are required")
        if "operation_filters" in case and (
            "snapshot_field" in case or not valid_operation_filters(case["operation_filters"])
        ):
            raise ValueError("A project case requires funder, active_only and city filters")
    return data


def verify_provenance(data, root=ROOT):
    """Check canonical text references; this cannot attest the server's data."""
    results = []
    for item in data["provenance"]:
        path = (Path(root) / item["path"]).resolve()
        result = {"label": item["label"], "path": item["path"], "expected_sha256": item["sha256"].lower()}
        try:
            canonical_bytes = path.read_bytes().replace(b"\r\n", b"\n")
            result["actual_sha256"] = hashlib.sha256(canonical_bytes).hexdigest()
            result["matches"] = result["actual_sha256"] == result["expected_sha256"]
        except OSError as exc:
            result.update(actual_sha256=None, matches=False, error=str(exc))
        results.append(result)
    return results


def check_snapshot_fact(case, response, snapshot):
    field = case["snapshot_field"]
    country = next((row for row in snapshot["countries"] if row["iso3"] == case["country"]), None)
    year_key, unit, period_type = SNAPSHOT_FIELDS[field]
    year = snapshot[year_key]
    value = country.get(field) if country else None
    evidence = response.get("structured_evidence")
    evidence = evidence if isinstance(evidence, dict) else {}
    facts = evidence.get("facts")
    matching = [
        fact for fact in facts if isinstance(fact, dict) and fact.get("field") == field
    ] if isinstance(facts, list) else []
    context_matches = (evidence.get("kind") == "snapshot_facts"
                       and evidence.get("iso3") == case["country"]
                       and evidence.get("edition") == snapshot["edition"])
    fact_matches = (
        type(value) in (int, float) and len(matching) == 1
        and type(matching[0].get("value")) in (int, float)
        and matching[0] == {"field": field, "year": year, "unit": unit,
                            "period_type": period_type, "value": value}
    )
    statement = ""
    if type(value) in (int, float):
        statement = (f"The VEGA score is {value:.0f}/100" if field == "risk_score"
                     else f"{year}: {value:.1f}% of GDP ({period_type})")
    paragraph = response["answer"].split("\n\n", 1)[0]
    shown = bool(statement and statement in paragraph)
    citation = evidence.get("citation")
    sources = [source for source in response["sources"] if isinstance(source, dict)
               and source.get("id") == citation]
    cited = bool(statement and citation and citation in CITATION.findall(paragraph) and len(sources) == 1
                 and sources[0].get("url") == MPO_URL
                 and sources[0].get("title") == f"World Bank MPO · {snapshot['edition_name']}"
                 and statement in str(sources[0].get("text", "")))
    return {
        "kind": "structured_snapshot_evidence",
        "description": f"Verify the {case['country']} {field} value, year, unit, display and cited MPO source",
        "reference_source": f"{SNAPSHOT_PATH} · {case['country']} · {field} · {year}",
        "passed": context_matches and fact_matches and shown and cited,
        "expected": {"iso3": case["country"], "edition": snapshot["edition"],
                     "field": field, "year": year, "unit": unit, "period_type": period_type, "value": value},
        "observed_facts": matching,
        "details": {"country_and_edition_match": context_matches, "fact_matches": fact_matches,
                    "shown_in_answer": shown, "cites_matching_source": cited},
    }


def valid_operation_filters(filters):
    return (
        isinstance(filters, dict) and set(filters) == {"funder", "active_only", "city"}
        and isinstance(filters["funder"], str) and bool(filters["funder"])
        and isinstance(filters["active_only"], bool)
        and (filters["city"] is None or isinstance(filters["city"], str) and bool(filters["city"]))
    )


def operation_row_matches(case, filters, row, linked_sources, lines_by_citation):
    if not isinstance(row, dict):
        return False
    citation = row.get("citation")
    title = row.get("title")
    source_id = row.get("source_id")
    status = row.get("status")
    record_type = row.get("record_type")
    if (not isinstance(citation, str) or not isinstance(title, str)
            or not isinstance(source_id, str) or source_id in ("", "unknown")
            or record_type not in ("project", "program")):
        return False
    expected_line = f"- {title} ({record_type.upper()} {source_id}, status: {status}) [{citation}]"
    city = filters["city"]
    excerpt = row.get("city_evidence")
    return (
        row.get("iso3") == case["country"]
        and isinstance(row.get("funders"), list) and filters["funder"] in row["funders"]
        and (not filters["active_only"] or status == "Active")
        and (not city or isinstance(excerpt, str) and city.casefold() in excerpt.casefold())
        and bool(row.get("url")) and linked_sources.get(citation) == row["url"]
        and lines_by_citation.get(citation) == expected_line
    )


def check_operation_list(case, response, evidence):
    filters = evidence.get("filters")
    rows = evidence.get("operations")
    limit = evidence.get("limit")
    has_more = evidence.get("has_more")
    scope_valid = (
        evidence.get("kind") == "operation_list" and evidence.get("iso3") == case["country"]
        and bool(evidence.get("release_id")) and valid_operation_filters(filters)
        and filters == case.get("operation_filters", filters)
    )
    lines = response["answer"].splitlines()
    lead = lines[0] if lines else ""
    cap_valid = False
    rows_match = False
    if isinstance(rows, list) and type(limit) is int and limit > 0 and type(has_more) is bool:
        if has_more:
            cap_valid = len(rows) == limit and lead.startswith(f"Showing the first {limit} ")
            cap_valid = cap_valid and "More matches are available." in lead
        else:
            expected_lead = f"Found {len(rows)} " if rows else "No operations matched "
            cap_valid = len(rows) <= limit and lead.startswith(expected_lead)
    if scope_valid and isinstance(rows, list):
        linked_sources = {source.get("id"): source.get("url") for source in response["sources"]
                          if isinstance(source, dict) and isinstance(source.get("id"), str)}
        lines_by_citation = {citation: line for line in lines[1:] for citation in CITATION.findall(line)}
        rows_match = (
            len(rows) == len(lines_by_citation) == sum(line.startswith("- ") for line in lines[1:])
            and all(operation_row_matches(case, filters, row, linked_sources, lines_by_citation) for row in rows)
        )
    return {
        "kind": "structured_operation_evidence",
        "description": "Check project list scope, returned row fields, operation citations and limit disclosure",
        "passed": scope_valid and cap_valid and rows_match,
        "details": {"scope_matches": scope_valid, "limit_disclosed": cap_valid, "rows_and_sources_match": rows_match},
    }


def score_case(case, response, snapshot=None):
    """Return pattern, citation and structured evidence checks."""
    if not isinstance(response, dict) or not isinstance(response.get("answer"), str):
        raise ValueError("Response must be an object with a string answer")
    if not isinstance(response.get("sources"), list):
        raise ValueError("Response must contain a sources list")
    answer = response["answer"]
    checks = []
    for kind in ("must_have", "must_not_have"):
        for rule in case[kind]:
            matched = any(re.search(pattern, answer, FLAGS) for pattern in rule["patterns"])
            check = {"kind": kind, "description": rule["description"],
                     "passed": matched if kind == "must_have" else not matched,
                     "matched": matched}
            if "source" in rule:
                check["reference_source"] = rule["source"]
            checks.append(check)

    references = [ref.upper() for ref in CITATION.findall(answer)]
    source_ids, invalid_sources = [], []
    for index, source in enumerate(response["sources"]):
        source_id = source.get("id") if isinstance(source, dict) else None
        if not isinstance(source_id, str) or not SOURCE_ID.fullmatch(source_id):
            invalid_sources.append(index)
        else:
            source_ids.append(source_id.upper())
    duplicates = sorted({item for item in source_ids if source_ids.count(item) > 1})
    unknown = sorted(set(references) - set(source_ids))
    if case["citation_required"]:
        checks.append({"kind": "citation_present", "description": "At least one inline [R#] reference",
                       "passed": bool(references), "references": references})
    checks.append({"kind": "citation_integrity", "description": "Inline references resolve to unique, well-formed source IDs",
                   "passed": not (unknown or duplicates or invalid_sources), "unknown_references": unknown,
                   "duplicate_source_ids": duplicates, "invalid_source_indexes": invalid_sources})
    evidence = response.get("structured_evidence")
    evidence = evidence if isinstance(evidence, dict) else {}
    structured_status = "not_applicable"
    if "snapshot_field" in case:
        if response.get("mode") != "generated":
            structured_status = "reference_unavailable"
            if snapshot is not None:
                checks.append(check_snapshot_fact(case, response, snapshot))
                structured_status = "checked"
    elif "operation_filters" in case or evidence.get("kind") == "operation_list":
        checks.append(check_operation_list(case, response, evidence))
        structured_status = "checked"
    return {"case_id": case["id"], "country": case["country"], "question": case["question"],
            "checks": checks, "structured_evidence_status": structured_status,
            "passed": all(check["passed"] for check in checks),
            "manual_review_required": True}


def call_chat(base_url, case, timeout):
    url = f"{base_url.rstrip('/')}/api/vega/countries/{case['country']}/chat"
    payload = json.dumps({"question": case["question"], "previous_question": ""}).encode("utf-8")
    request = Request(url, data=payload, headers={"Content-Type": "application/json", "Accept": "application/json"}, method="POST")
    try:
        with urlopen(request, timeout=timeout) as response:
            return {"url": url, "status": response.status, "body": response.read().decode("utf-8", errors="replace")}
    except HTTPError as exc:
        return {"url": url, "status": exc.code, "body": exc.read().decode("utf-8", errors="replace")}


def evaluate(base_url, data, timeout, provenance):
    snapshot = None
    if any(item["path"] == SNAPSHOT_PATH and item["matches"] for item in provenance):
        snapshot = json.loads((ROOT / SNAPSHOT_PATH).read_text(encoding="utf-8"))
    results = []
    for case in data["cases"]:
        http = None
        try:
            http = call_chat(base_url, case, timeout)
            if not 200 <= http["status"] < 300:
                raise ValueError(f"HTTP status {http['status']}")
            response = json.loads(http["body"])
            result = score_case(case, response, snapshot)
            result["response"] = response
        except (URLError, OSError, ValueError, TimeoutError) as exc:
            result = {"case_id": case["id"], "country": case["country"], "question": case["question"],
                      "passed": False, "checks": [], "error": str(exc), "manual_review_required": True}
        # Preserve the complete HTTP body even for HTTP errors and invalid JSON.
        if http is not None:
            result["http"] = http
        results.append(result)
    checks = [check for result in results for check in result["checks"]]
    structured_checks = [check for check in checks if check["kind"].startswith("structured_")]
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "base_url": base_url,
        "reference_status": data.get("status", "unspecified"),
        "reference_note": data.get("review_note", ""),
        "provenance_scope": "Local reference files only; server data and other retrieval sources are not verified.",
        "provenance": provenance,
        "manual_review_required": True,
        "summary": {"label": "Automated pattern, citation-ID and structured evidence checks",
                    "cases_total": len(results), "cases_all_checks_passed": sum(result["passed"] for result in results),
                    "cases_with_errors": sum("error" in result for result in results),
                    "checks_total": len(checks), "checks_passed": sum(check["passed"] for check in checks),
                    "structured_checks_total": len(structured_checks),
                    "structured_checks_passed": sum(check["passed"] for check in structured_checks)},
        "cases": results,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True, help="Running API origin, e.g. http://127.0.0.1:8000")
    parser.add_argument("--output", required=True, type=Path, help="JSON report path; existing files are not overwritten")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--timeout", type=float, default=30, help="HTTP timeout per case in seconds")
    parser.add_argument("--allow-drift", action="store_true", help="Warn and continue if local reference files differ or are missing")
    args = parser.parse_args(argv)
    parsed = urlsplit(args.base_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.query or parsed.fragment or parsed.username or parsed.password:
        parser.error("--base-url must be an HTTP(S) URL without credentials, query, or fragment")
    if not 0 < args.timeout < float("inf"):
        parser.error("--timeout must be a positive finite number")
    try:
        data = load_cases(args.cases)
        provenance = verify_provenance(data)
        drift = [item for item in provenance if not item["matches"]]
        for item in drift:
            print(f"WARNING: reference drift or missing file: {item['path']} (expected {item['expected_sha256']}, actual {item['actual_sha256']})", file=sys.stderr)
        if drift and not args.allow_drift:
            print("Refusing to evaluate; use --allow-drift to run with a warning.", file=sys.stderr)
            return 2
        # Reserve the output before network calls, without overwriting user data.
        with args.output.open("x", encoding="utf-8") as output:
            report = evaluate(args.base_url, data, args.timeout, provenance)
            json.dump(report, output, ensure_ascii=False, indent=2)
            output.write("\n")
    except (OSError, ValueError, KeyError, TypeError, re.error) as exc:
        print(f"Evaluation error: {exc}", file=sys.stderr)
        return 2
    summary = report["summary"]
    print(f"Automated checks: {summary['checks_passed']}/{summary['checks_total']}; "
          f"cases passing all checks: {summary['cases_all_checks_passed']}/{summary['cases_total']}; "
          f"errors: {summary['cases_with_errors']}. Manual review required.")
    if summary.get("structured_checks_total"):
        print(f"Structured evidence checks: {summary['structured_checks_passed']}/{summary['structured_checks_total']}.")
    print(f"Report: {args.output}")
    return 0 if all(case["passed"] for case in report["cases"]) else 1


if __name__ == "__main__":
    sys.exit(main())
