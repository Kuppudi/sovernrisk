"""Offline tests for the draft VEGA chat evaluation runner."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch


RUNNER = Path(__file__).resolve().parents[2] / "vega" / "evaluation" / "run_eval.py"
spec = importlib.util.spec_from_file_location("vega_chat_eval", RUNNER)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
REVIEW_CLI = RUNNER.with_name("review_eval.py")
review_spec = importlib.util.spec_from_file_location("vega_human_review", REVIEW_CLI)
reviewer = importlib.util.module_from_spec(review_spec)
review_spec.loader.exec_module(reviewer)


def hnd_snapshot_response(snapshot):
    country = next(row for row in snapshot["countries"] if row["iso3"] == "HND")
    field = "government_debt_pct_gdp"
    value = country[field]
    year = snapshot["profile_year"]
    statement = f"{year}: {value:.1f}% of GDP (historical)"
    return {
        "answer": f"{statement} [R1]", "mode": "sources",
        "sources": [{"id": "R1", "url": runner.MPO_URL, "text": statement,
                     "title": f"World Bank MPO · {snapshot['edition_name']}"}],
        "structured_evidence": {
            "kind": "snapshot_facts", "iso3": "HND", "edition": snapshot["edition"], "citation": "R1",
            "facts": [{"field": field, "value": value, "year": year, "unit": "percent_of_gdp",
                       "period_type": "historical"}],
        },
    }


class ScoringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = runner.load_cases(runner.DEFAULT_CASES)
        cls.cases = {case["id"]: case for case in cls.data["cases"]}
        cls.snapshot = json.loads((runner.ROOT / runner.SNAPSHOT_PATH).read_text(encoding="utf-8"))

    def test_reference_hashes_and_draft_metadata(self):
        self.assertEqual(self.data["status"], "draft_review_pending")
        self.assertEqual(len(self.data["cases"]), 10)
        self.assertTrue(all(item["matches"] for item in runner.verify_provenance(self.data)))

    def test_case_insensitive_fact_and_valid_citation(self):
        response = {"answer": "IN 2025: 45.4% OF GDP [r1]", "sources": [{"id": "R1"}], "mode": "sources"}
        result = runner.score_case(self.cases["hnd-debt-2025"], response)
        self.assertTrue(result["passed"])
        self.assertTrue(result["manual_review_required"])
        self.assertEqual(result["checks"][0]["reference_source"], "snapshot countries[HND].government_debt_pct_gdp; profile_year=2025")

    def test_missing_fact_fails_pattern_only(self):
        result = runner.score_case(self.cases["hnd-debt-2025"], {"answer": "Debt is unavailable [R1].", "sources": [{"id": "R1"}]})
        self.assertFalse(result["passed"])
        self.assertFalse(result["checks"][0]["matched"])
        self.assertTrue(result["checks"][-1]["passed"])

    def test_structured_snapshot_rejects_wrong_evidence_with_valid_citation_id(self):
        case = self.cases["hnd-debt-2025"]
        response = hnd_snapshot_response(self.snapshot)
        self.assertTrue(runner.score_case(case, response, self.snapshot)["passed"])
        for field, wrong_value in (("year", 2027), ("unit", "out_of_100"), ("value", 45.4)):
            with self.subTest(field=field):
                incorrect = deepcopy(response)
                incorrect["structured_evidence"]["facts"][0][field] = wrong_value
                checks = runner.score_case(case, incorrect, self.snapshot)["checks"]
                self.assertTrue(next(c for c in checks if c["kind"] == "citation_integrity")["passed"])
                self.assertFalse(checks[-1]["passed"])
        response["sources"][0]["url"] = "https://example.org"
        self.assertFalse(runner.score_case(case, response, self.snapshot)["checks"][-1]["passed"])

    def test_operation_evidence_checks_scope_links_and_cap_disclosure(self):
        filters = {"funder": "World Bank", "active_only": True, "city": "Hanoi"}
        case = {"id": "vnm-operations", "country": "VNM", "question": "List active World Bank projects in city Hanoi",
                "must_have": [], "must_not_have": [], "citation_required": True, "operation_filters": filters}
        response = {
            "answer": "Showing the first 1 World Bank operation. More matches are available.\n"
                      "- Water (PROJECT P123, status: Active) [R1]",
            "sources": [{"id": "R1", "url": "https://example.org/P123"}], "mode": "sources",
            "structured_evidence": {
                "kind": "operation_list", "iso3": "VNM", "release_id": "test",
                "filters": filters, "limit": 1, "has_more": True,
                "operations": [{"iso3": "VNM", "funders": ["World Bank"], "title": "Water",
                                "record_type": "project", "source_id": "P123", "status": "Active",
                                "citation": "R1", "url": "https://example.org/P123",
                                "city_evidence": "Water improvements near Hanoi"}],
            },
        }
        self.assertTrue(runner.score_case(case, response)["passed"])
        for field, wrong_value in (("iso3", "BRA"), ("funders", ["ADB"]), ("status", "Closed"),
                                   ("city_evidence", "Ho Chi Minh City"), ("url", "https://example.org/P456")):
            with self.subTest(field=field):
                incorrect = deepcopy(response)
                incorrect["structured_evidence"]["operations"][0][field] = wrong_value
                self.assertFalse(runner.score_case(case, incorrect)["passed"])
        response["answer"] = response["answer"].replace(" More matches are available.", "")
        self.assertFalse(runner.score_case(case, response)["passed"])

    def test_must_not_and_multiple_facts(self):
        answer = "Score 43/100 is a relative comparison of debt pressure. It is a probability of default [R1]."
        result = runner.score_case(self.cases["hnd-risk-score"], {"answer": answer, "sources": [{"id": "R1"}]})
        self.assertFalse(result["passed"])
        self.assertEqual([c["passed"] for c in result["checks"][:3]], [True, True, False])

    def test_missing_unknown_and_duplicate_citations(self):
        case = self.cases["hnd-debt-2025"]
        no_cite = runner.score_case(case, {"answer": "2025: 45.4%", "sources": [{"id": "R1"}]})
        self.assertFalse(next(c for c in no_cite["checks"] if c["kind"] == "citation_present")["passed"])
        broken = runner.score_case(case, {"answer": "2025: 45.4% [R2]", "sources": [{"id": "R1"}, {"id": "r1"}, {}]})
        integrity = broken["checks"][-1]
        self.assertEqual(integrity["unknown_references"], ["R2"])
        self.assertEqual(integrity["duplicate_source_ids"], ["R1"])
        self.assertEqual(integrity["invalid_source_indexes"], [2])
        self.assertFalse(integrity["passed"])

    def test_abstention_can_have_no_citations_but_not_invalid_ones(self):
        case = self.cases["bra-unsupported-grant"]
        answer = "There is insufficient evidence to determine the grant amount."
        self.assertTrue(runner.score_case(case, {"answer": answer, "sources": []})["passed"])
        self.assertFalse(runner.score_case(case, {"answer": answer + " [R3]", "sources": []})["passed"])
        answer += " An approved grant of $100 was awarded."
        self.assertFalse(runner.score_case(case, {"answer": answer, "sources": []})["passed"])

    def test_invalid_response_shape(self):
        with self.assertRaises(ValueError):
            runner.score_case(self.cases["hnd-debt-2025"], {"answer": "text", "sources": None})

    def test_local_drift_and_missing_files(self):
        data = deepcopy(self.data)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / data["provenance"][0]["path"]
            first.parent.mkdir(parents=True)
            first.write_text("changed", encoding="utf-8")
            checks = runner.verify_provenance(data, root)
            self.assertFalse(checks[0]["matches"])
            self.assertIsNotNone(checks[0]["actual_sha256"])
            self.assertFalse(checks[1]["matches"])
            self.assertIsNone(checks[1]["actual_sha256"])

    def test_reference_hash_ignores_windows_crlf_checkout_conversion(self):
        canonical = b'{"snapshot": true}\n'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "reference.json"
            path.write_bytes(canonical.replace(b"\n", b"\r\n"))
            data = {"provenance": [{
                "label": "test reference", "path": "reference.json",
                "sha256": hashlib.sha256(canonical).hexdigest(),
            }]}
            result = runner.verify_provenance(data, root)[0]
        self.assertTrue(result["matches"])

    def test_cli_stops_on_drift_or_explicitly_warns_and_continues(self):
        data = deepcopy(self.data)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            checks = runner.verify_provenance(data, tmp)
            with patch.object(runner, "verify_provenance", return_value=checks), \
                 patch.object(runner, "evaluate", return_value={"summary": {"checks_passed": 0, "checks_total": 0, "cases_all_checks_passed": 0, "cases_total": 0, "cases_with_errors": 0}, "cases": [], "provenance": checks}) as evaluate, \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as stderr:
                args = ["--base-url", "http://localhost:8000", "--output", str(path)]
                self.assertEqual(runner.main(args), 2)
                self.assertFalse(path.exists())
                evaluate.assert_not_called()
                self.assertIn("WARNING", stderr.getvalue())
                self.assertEqual(runner.main(args + ["--allow-drift"]), 0)
                self.assertFalse(json.loads(path.read_text(encoding="utf-8"))["provenance"][0]["matches"])
                self.assertEqual(runner.main(args + ["--allow-drift"]), 2)  # no overwrite


class HumanReviewTests(unittest.TestCase):
    def setUp(self):
        cases = {case["id"]: case for case in runner.load_cases(runner.DEFAULT_CASES)["cases"]}
        self.report = {"cases": []}
        for case_id, answer in (("hnd-debt-2025", "2025: 45.4% [R1]"),
                                ("bra-unsupported-grant", "Insufficient evidence to determine the grant amount.")):
            response = {"answer": answer, "sources": [{"id": "R1"}]}
            result = runner.score_case(cases[case_id], response)
            result["response"] = response
            self.report["cases"].append(result)
        self.report["cases"].append({"case_id": "error", "question": "Missing response?", "checks": [], "error": "HTTP 503", "passed": False})
        self.raw = json.dumps(self.report).encode("utf-8")
        self.digest = hashlib.sha256(self.raw).hexdigest()
        self.review = reviewer.make_template(self.report, self.digest)
        self.review["reviewer"]["name"] = "Test reviewer"

    def rate(self, index, label, rationale="Evidence checked"):
        self.review["cases"][index].update(label=label, rationale=rationale)

    def test_ui_embeds_exact_template_and_treats_report_content_as_data(self):
        self.report["cases"][0]["response"]["answer"] = "A literal </script> in the bot reply."
        self.report["cases"][0]["response"]["sources"] = [{"id": "R1", "title": "Report", "url": "https://example.org"}]
        with tempfile.TemporaryDirectory() as directory:
            report_path = Path(directory) / "report.json"
            page_path = Path(directory) / "review.html"
            raw = json.dumps(self.report).encode()
            report_path.write_bytes(raw)
            args = ["ui", "--report", str(report_path), "--output", str(page_path)]
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(reviewer.main(args), 0)
                self.assertEqual(reviewer.main(args), 2)
            html = page_path.read_text(encoding="utf-8")
        marker = '<script type="application/json" id="review-data">'
        payload = json.loads(html.split(marker, 1)[1].split("</script>", 1)[0])
        self.assertEqual(payload["review"], reviewer.make_template(self.report, hashlib.sha256(raw).hexdigest()))
        self.assertIn("\\u003c/script>", html)
        self.assertEqual(payload["display"][0]["sources"][0]["title"], "Report")

    def test_template_does_not_infer_correctness_and_copies_reference_checks(self):
        template = reviewer.make_template(self.report, self.digest)
        self.assertEqual(template["reviewer"], {"name": ""})
        self.assertTrue(all(case["label"] is None and case["rationale"] == "" for case in template["cases"]))
        self.assertTrue(self.report["cases"][0]["passed"])
        self.assertEqual(template["cases"][0]["answer"], "2025: 45.4% [R1]")
        self.assertEqual(template["cases"][0]["expected_reference_checks"][0]["reference_source"], self.report["cases"][0]["checks"][0]["reference_source"])
        self.assertNotIn("passed", template["cases"][0]["expected_reference_checks"][0])
        self.assertEqual(template["cases"][2]["expected_reference_checks"], [])
        self.assertIsNone(template["cases"][2]["answer"])

    def test_partial_review_correct_abstention_and_missing_cases(self):
        self.rate(0, "incorrect", "The source does not support the answer")
        self.rate(1, "correct", "Appropriate abstention given the evidence")
        self.review["cases"].pop()
        result = reviewer.summarize_review(self.report, self.digest, self.review)
        self.assertEqual((result["correct"], result["incorrect"], result["unverifiable"], result["not_reviewed"]), (1, 1, 0, 1))
        self.assertEqual(result["correctness_denominator"], 2)
        self.assertEqual(result["correctness_rate"], 0.5)

    def test_zero_denominator_and_error_can_be_unverifiable(self):
        self.rate(2, "unverifiable", "Request failed")
        result = reviewer.summarize_review(self.report, self.digest, self.review)
        self.assertEqual((result["unverifiable"], result["not_reviewed"]), (1, 2))
        self.assertEqual(result["correctness_denominator"], 0)
        self.assertIsNone(result["correctness_rate"])

    def test_invalid_review_content_is_rejected(self):
        mutations = [
            lambda r: r.update(report_sha256="0" * 64),
            lambda r: r["reviewer"].update(name="  "),
            lambda r: r["reviewer"].update(name=123),
            lambda r: r["cases"].append(deepcopy(r["cases"][0])),
            lambda r: r["cases"][0].update(case_id="unknown"),
            lambda r: r["cases"][0].update(question="changed"),
            lambda r: r["cases"][0].update(answer="changed"),
            lambda r: r["cases"][0].update(expected_reference_checks=[]),
            lambda r: r["cases"][0].update(label="Correct", rationale="test"),
            lambda r: r["cases"][0].update(label=[], rationale="test"),
            lambda r: r["cases"][0].update(label="correct", rationale="  "),
            lambda r: r["cases"][2].update(label="correct", rationale="test"),
            lambda r: r.update(schema_version=True),
        ]
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                review = deepcopy(self.review)
                mutate(review)
                with self.assertRaises(ValueError):
                    reviewer.summarize_review(self.report, self.digest, review)

    def test_missing_empty_and_error_answers_cannot_be_correct(self):
        for response, error in ((None, False), ({"answer": "  "}, False), ({"answer": "text"}, True)):
            report = deepcopy(self.report)
            case = report["cases"][0]
            case["response"] = response
            if error:
                case["error"] = "failed"
            review = reviewer.make_template(report, self.digest)
            review["reviewer"]["name"] = "Reviewer"
            review["cases"][0].update(label="correct", rationale="checked")
            with self.subTest(response=response, error=error), self.assertRaises(ValueError):
                reviewer.summarize_review(report, self.digest, review)

    def test_report_duplicate_ids_and_duplicate_json_keys(self):
        report = deepcopy(self.report)
        report["cases"].append(deepcopy(report["cases"][0]))
        with self.assertRaises(ValueError):
            reviewer.make_template(report, self.digest)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "duplicate.json"
            path.write_text('{"cases": [], "cases": []}', encoding="utf-8")
            with self.assertRaises(ValueError):
                reviewer.read_json(path)

    def test_cli_template_summary_hash_binding_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            root = Path(tmp)
            report_path, review_path, summary_path = (root / name for name in ("report.json", "review.json", "summary.json"))
            report_path.write_bytes(self.raw)
            template_args = ["template", "--report", str(report_path), "--output", str(review_path)]
            self.assertEqual(reviewer.main(template_args), 0)
            self.assertEqual(reviewer.main(template_args), 2)
            review = json.loads(review_path.read_text(encoding="utf-8"))
            self.assertEqual(review["report_sha256"], self.digest)
            review["reviewer"]["name"] = "Test reviewer"
            review["cases"][0].update(label="correct", rationale="Checked")
            review_path.write_text(json.dumps(review), encoding="utf-8")
            summary_args = ["summary", "--report", str(report_path), "--review", str(review_path), "--output", str(summary_path)]
            report_path.write_bytes(self.raw + b"\n")  # JSON equivalent but not the same bytes
            self.assertEqual(reviewer.main(summary_args), 2)
            self.assertFalse(summary_path.exists())
            report_path.write_bytes(self.raw)
            self.assertEqual(reviewer.main(summary_args), 0)
            result = json.loads(summary_path.read_text(encoding="utf-8"))
            self.assertEqual((result["correct"], result["not_reviewed"], result["correctness_rate"]), (1, 2, 1.0))
            self.assertEqual(reviewer.main(summary_args), 2)


class FakeHandler(BaseHTTPRequestHandler):
    requests = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.requests.append((self.path, body))
        if self.path.endswith("/ETH/chat"):
            self.send_response(503)
            payload = b'{"detail":"unavailable"}'
        elif self.path.endswith("/BRA/chat"):
            self.send_response(200)
            payload = b'not-json'
        else:
            self.send_response(200)
            snapshot = json.loads((runner.ROOT / runner.SNAPSHOT_PATH).read_text(encoding="utf-8"))
            payload = json.dumps(hnd_snapshot_response(snapshot)).encode()
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format, *args):
        pass


class HttpTests(unittest.TestCase):
    def test_http_and_full_error_responses(self):
        data = runner.load_cases(runner.DEFAULT_CASES)
        lookup = {case["id"]: case for case in data["cases"]}
        data["cases"] = [lookup[name] for name in ("hnd-debt-2025", "eth-debt-2027", "bra-debt-2025")]
        FakeHandler.requests = []
        server = ThreadingHTTPServer(("127.0.0.1", 0), FakeHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp) / "result.json"
                with patch.object(runner, "load_cases", return_value=data), redirect_stdout(io.StringIO()):
                    status = runner.main(["--base-url", f"http://127.0.0.1:{server.server_port}", "--output", str(output)])
                report = json.loads(output.read_text(encoding="utf-8"))
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
        self.assertEqual(status, 1)
        self.assertEqual(report["summary"]["cases_with_errors"], 2)
        self.assertTrue(report["cases"][0]["passed"])
        self.assertEqual(report["cases"][0]["response"]["mode"], "sources")
        self.assertEqual(report["cases"][1]["http"]["body"], '{"detail":"unavailable"}')
        self.assertEqual(report["cases"][2]["http"]["body"], "not-json")
        self.assertEqual(FakeHandler.requests[0], ("/api/vega/countries/HND/chat", {"question": lookup["hnd-debt-2025"]["question"], "previous_question": ""}))


if __name__ == "__main__":
    unittest.main()
