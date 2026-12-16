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
    return data


def verify_provenance(data, root=ROOT):
    """Check local reference inputs only; this cannot attest the server's data."""
    results = []
    for item in data["provenance"]:
        path = (Path(root) / item["path"]).resolve()
        result = {"label": item["label"], "path": item["path"], "expected_sha256": item["sha256"].lower()}
        try:
            result["actual_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            result["matches"] = result["actual_sha256"] == result["expected_sha256"]
        except OSError as exc:
            result.update(actual_sha256=None, matches=False, error=str(exc))
        results.append(result)
    return results


def score_case(case, response):
    """Return observable pattern/citation checks, not a judgment of correctness."""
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
    return {"case_id": case["id"], "country": case["country"], "question": case["question"],
            "checks": checks, "passed": all(check["passed"] for check in checks),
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
    results = []
    for case in data["cases"]:
        http = None
        try:
            http = call_chat(base_url, case, timeout)
            if not 200 <= http["status"] < 300:
                raise ValueError(f"HTTP status {http['status']}")
            response = json.loads(http["body"])
            result = score_case(case, response)
            result["response"] = response
        except (URLError, OSError, ValueError, TimeoutError) as exc:
            result = {"case_id": case["id"], "country": case["country"], "question": case["question"],
                      "passed": False, "checks": [], "error": str(exc), "manual_review_required": True}
        # Preserve the complete HTTP body even for HTTP errors and invalid JSON.
        if http is not None:
            result["http"] = http
        results.append(result)
    checks = [check for result in results for check in result["checks"]]
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "base_url": base_url,
        "reference_status": data.get("status", "unspecified"),
        "reference_note": data.get("review_note", ""),
        "provenance_scope": "Local reference files only; server data and other retrieval sources are not verified.",
        "provenance": provenance,
        "manual_review_required": True,
        "summary": {"label": "Automated pattern and citation-ID checks only; not correctness or groundedness",
                    "cases_total": len(results), "cases_all_checks_passed": sum(result["passed"] for result in results),
                    "cases_with_errors": sum("error" in result for result in results),
                    "checks_total": len(checks), "checks_passed": sum(check["passed"] for check in checks)},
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
    print(f"Report: {args.output}")
    return 0 if all(case["passed"] for case in report["cases"]) else 1


if __name__ == "__main__":
    sys.exit(main())