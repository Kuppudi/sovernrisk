#!/usr/bin/env python3
"""Prepare and aggregate human reviews of VEGA evaluation reports, offline."""

import argparse
import hashlib
import hmac
import json
from pathlib import Path
import sys


LABELS = {"correct", "incorrect", "unverifiable"}


def _object_without_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError(f"Invalid JSON value: {value}")


def read_json(path):
    raw = Path(path).read_bytes()
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_object_without_duplicates,
                      parse_constant=_invalid_constant)
    return raw, data


def report_cases(report):
    """Extract immutable review context; automatic outcomes are not labels."""
    if not isinstance(report, dict) or not isinstance(report.get("cases"), list):
        raise ValueError("Report must contain a cases list")
    cases = {}
    for case in report["cases"]:
        if not isinstance(case, dict):
            raise ValueError("Report cases must be objects")
        case_id, question = case.get("case_id"), case.get("question")
        if not isinstance(case_id, str) or not case_id.strip() or case_id in cases:
            raise ValueError("Report case IDs must be nonempty and unique")
        if not isinstance(question, str) or not question.strip():
            raise ValueError(f"Invalid question for {case_id}")
        response = case.get("response")
        if response is not None and not isinstance(response, dict):
            raise ValueError(f"Invalid response for {case_id}")
        answer = response.get("answer") if response is not None else None
        if answer is not None and not isinstance(answer, str):
            raise ValueError(f"Invalid answer for {case_id}")
        checks = case.get("checks")
        if not isinstance(checks, list):
            raise ValueError(f"Invalid checks for {case_id}")
        expected = []
        for check in checks:
            if not isinstance(check, dict) or not isinstance(check.get("kind"), str) or not isinstance(check.get("description"), str):
                raise ValueError(f"Invalid check for {case_id}")
            item = {"kind": check["kind"], "description": check["description"]}
            if "reference_source" in check:
                if not isinstance(check["reference_source"], str):
                    raise ValueError(f"Invalid reference source for {case_id}")
                item["reference_source"] = check["reference_source"]
            expected.append(item)
        cases[case_id] = {
            "case_id": case_id, "question": question, "answer": answer,
            "expected_reference_checks": expected,
        }
    return cases


def make_template(report, report_sha256):
    return {
        "schema_version": 1,
        "report_sha256": report_sha256,
        "reviewer": {"name": ""},
        "cases": [dict(case, label=None, rationale="") for case in report_cases(report).values()],
    }


def review_page(report, report_sha256, report_name):
    review = make_template(report, report_sha256)
    display = []
    for case, entry in zip(report["cases"], review["cases"], strict=True):
        response = case.get("response") or {}
        display.append({
            "case_id": case["case_id"],
            "country": case.get("country"),
            "mode": response.get("mode"),
            "sources": response.get("sources") or [],
            "checks": [{**context, "passed": check.get("passed")}
                       for context, check in zip(entry["expected_reference_checks"], case["checks"], strict=True)],
            "error": case.get("error"),
        })
    data = json.dumps({"report_name": report_name, "review": review, "display": display},
                      ensure_ascii=True, allow_nan=False).replace("<", "\\u003c")
    source = Path(__file__).with_name("review.html").read_text(encoding="utf-8")
    return source.replace("<!-- REVIEW_DATA -->", data, 1)


def summarize_review(report, report_sha256, review):
    cases = report_cases(report)
    if not isinstance(review, dict) or set(review) != {"schema_version", "report_sha256", "reviewer", "cases"}:
        raise ValueError("Review must contain schema_version, report_sha256, reviewer, and cases")
    if type(review["schema_version"]) is not int or review["schema_version"] != 1:
        raise ValueError("Unsupported review schema version")
    digest = review["report_sha256"]
    if not isinstance(digest, str) or not hmac.compare_digest(digest, report_sha256):
        raise ValueError("Review report SHA256 does not match the report")
    reviewer = review["reviewer"]
    if not isinstance(reviewer, dict) or set(reviewer) != {"name"} or not isinstance(reviewer["name"], str) or not reviewer["name"].strip():
        raise ValueError("Reviewer name must be a nonempty string")
    if not isinstance(review["cases"], list):
        raise ValueError("Review cases must be a list")
    counts = {"correct": 0, "incorrect": 0, "unverifiable": 0, "not_reviewed": 0}
    seen = set()
    original = {case["case_id"]: case for case in report["cases"]}
    for entry in review["cases"]:
        if not isinstance(entry, dict) or set(entry) != {"case_id", "question", "answer", "expected_reference_checks", "label", "rationale"}:
            raise ValueError("Invalid review case fields")
        case_id = entry["case_id"]
        if not isinstance(case_id, str) or case_id not in cases:
            raise ValueError(f"Unknown review case ID: {case_id!r}")
        if case_id in seen:
            raise ValueError(f"Duplicate review case ID: {case_id}")
        seen.add(case_id)
        for field in ("question", "answer", "expected_reference_checks"):
            if entry[field] != cases[case_id][field]:
                raise ValueError(f"Review {field} does not match report for {case_id}")
        label, rationale = entry["label"], entry["rationale"]
        if label is not None and (not isinstance(label, str) or label not in LABELS):
            raise ValueError(f"Invalid review label for {case_id}")
        if not isinstance(rationale, str) or (label is not None and not rationale.strip()):
            raise ValueError(f"A nonempty rationale is required for rated case {case_id}")
        if label == "correct" and ("error" in original[case_id] or not isinstance(entry["answer"], str) or not entry["answer"].strip()):
            raise ValueError(f"Missing or error response cannot be rated correct: {case_id}")
        counts[label if label is not None else "not_reviewed"] += 1
    counts["not_reviewed"] += len(cases) - len(seen)
    denominator = counts["correct"] + counts["incorrect"]
    return {
        "schema_version": 1, "report_sha256": report_sha256,
        "reviewer": reviewer, "cases_total": len(cases), **counts,
        "correctness_denominator": denominator,
        "correctness_rate": counts["correct"] / denominator if denominator else None,
        "note": "Human labels only; references remain draft and review pending. Reviewer identity is self-reported.",
    }


def write_json(path, data):
    with Path(path).open("x", encoding="utf-8") as output:
        json.dump(data, output, ensure_ascii=False, indent=2, allow_nan=False)
        output.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    template = subparsers.add_parser("template", help="Create a blank human review")
    template.add_argument("--report", type=Path, required=True)
    template.add_argument("--output", type=Path, required=True)
    ui = subparsers.add_parser("ui", help="Create a self-contained browser review page")
    ui.add_argument("--report", type=Path, required=True)
    ui.add_argument("--output", type=Path, required=True)
    summary = subparsers.add_parser("summary", help="Validate and summarize a completed or partial review")
    summary.add_argument("--report", type=Path, required=True)
    summary.add_argument("--review", type=Path, required=True)
    summary.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        raw, report = read_json(args.report)
        digest = hashlib.sha256(raw).hexdigest()
        if args.command == "ui":
            page = review_page(report, digest, args.report.name)
            with args.output.open("x", encoding="utf-8") as output:
                output.write(page)
        elif args.command == "template":
            result = make_template(report, digest)
            write_json(args.output, result)
        else:
            _, review = read_json(args.review)
            result = summarize_review(report, digest, review)
            write_json(args.output, result)
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        print(f"Review error: {exc}", file=sys.stderr)
        return 2
    if args.command == "summary":
        print(f"Human review: {result['correct']} correct, {result['incorrect']} incorrect, "
              f"{result['unverifiable']} unverifiable, {result['not_reviewed']} not reviewed; "
              f"correctness rate: {result['correctness_rate']} (denominator {result['correctness_denominator']}).")
    print(f"{args.command.capitalize()} written: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
