import asyncio
import base64
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from docx import Document as WordDocument
from httpx import ASGITransport, AsyncClient

import review_api
from foundry_model import FoundryInvocationError
from main import app
from response_review import Document, ReviewError, ReviewService, extract_docx, library_document, validate_assessments
from template_checker import PLACEHOLDER, TemplateCheckError

PROJECT = "P131558"
OTHER_PROJECT = "P169954"
ANSWERS = {
    "DEMO-01": "Foundations first, then cable routes and earthing; outage boundaries agreed with the operator.",
    "DEMO-02": "Foundation acceptance, earthing test records, protection checks and operator commissioning sign-off.",
    "DEMO-03": "Our lead engineer holds ISO 9001 certification and delivered ten substations.",
    "DEMO-04": "Programme is 18 months with weekly risk reviews and no exceptions to the RFP.",
}


def edit_docx(content, edit):
    document = WordDocument(io.BytesIO(content))
    edit(document)
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


def fill_vendor(content, answers=ANSWERS, fill_rest=True):
    def edit(document):
        for table in document.tables:
            if table.rows[0].cells[0].text.strip() == "Buyer ID":
                for row in table.rows[1:]:
                    answer = answers.get(row.cells[0].text.strip())
                    if answer is not None:
                        row.cells[2].text = answer
        if fill_rest:
            paragraphs = list(document.paragraphs)
            for table in document.tables:
                for row in table.rows:
                    for cell in row.cells:
                        paragraphs.extend(cell.paragraphs)
            for paragraph in paragraphs:
                if PLACEHOLDER.search(paragraph.text):
                    paragraph.text = PLACEHOLDER.sub("Completed by the vendor.", paragraph.text)
    return edit_docx(content, edit)


def change_buyer_requirement(content, requirement_id, text):
    def edit(document):
        for table in document.tables:
            for row in table.rows:
                if row.cells[0].text.strip() == requirement_id:
                    row.cells[1].text = text
    return edit_docx(content, edit)


class FakeModel:
    def __init__(self, respond=None, configured=True, error=None):
        self.respond, self.configured, self.error, self.payloads = respond, configured, error, []

    def status(self):
        return {"configured": self.configured, "deployment": "test-deployment"}

    async def complete_json(self, system, payload):
        self.payloads.append((system, payload))
        if self.error:
            raise self.error
        return self.respond(payload) if self.respond else {"assessments": []}


def assessment(requirement_id, status, quote="", reason="Because."):
    return {"requirement_id": requirement_id, "status": status, "quote": quote, "reason": reason}


def mixed_result(payload):
    return {"assessments": [
        assessment("DEMO-01", "addressed", "Foundations first, then cable routes and earthing"),
        assessment("DEMO-02", "partially_addressed", "Foundation acceptance, earthing test records"),
        assessment("DEMO-03", "unsupported_claim", "ISO 9001 certification", "No certificate is cited."),
        assessment("DEMO-04", "contradicted", "no exceptions to the RFP", "Conflicts with the RFP."),
    ]}


class ReviewTestCase(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.buyer = library_document(PROJECT, "buyer-rfp")
        self.template = library_document(PROJECT, "vendor-response")

    def service(self, model=None):
        return ReviewService(model or FakeModel(), Path(self.tmp.name))

    async def run_review(self, service, buyer=None, vendor=None, use_model=True):
        run = service.start(buyer or self.buyer, vendor or Document("response.docx", fill_vendor(self.template.content)), "test", use_model)
        await asyncio.gather(*service.tasks)
        return run

    @staticmethod
    def stage_status(run):
        return {stage["key"]: stage["status"] for stage in run.stages}


class StageAndCheckTests(ReviewTestCase):
    async def test_blank_template_lists_every_missing_field_and_skips_the_model(self):
        model = FakeModel()
        service = self.service(model)
        run = await self.run_review(service, vendor=self.template)
        self.assertEqual(run.status, "awaiting_reviewer")
        self.assertEqual(model.payloads, [])
        self.assertEqual(self.stage_status(run), {
            "intake": "complete", "extract": "complete", "checks": "complete", "model": "skipped",
            "validate": "skipped", "reviewer": "waiting", "save": "pending"})
        self.assertEqual(run.current_stage, "reviewer")
        self.assertEqual([f["kind"] for f in run.findings], ["missing_response"] * 4)
        self.assertIn("DEMO-04: response and source document/version/page", run.missing_fields)
        self.assertEqual(len(run.missing_fields), len(PLACEHOLDER.findall(extract_docx(self.template.content))))
        self.assertEqual(run.readiness(), "incomplete")

    async def test_supported_unsupported_contradicted_and_partial_findings_come_from_validated_model_output(self):
        model = FakeModel(mixed_result)
        run = await self.run_review(self.service(model))
        self.assertEqual(self.stage_status(run)["model"], "complete")
        self.assertEqual(self.stage_status(run)["validate"], "complete")
        self.assertEqual(run.deployment, "test-deployment")
        statuses = {f["requirement_id"]: f["status"] for f in run.findings}
        self.assertEqual(statuses, {"DEMO-02": "partially_addressed", "DEMO-03": "unsupported_claim", "DEMO-04": "contradicted"})
        self.assertTrue(all(f["source"] == "azure_openai" and f["can_accept"] for f in run.findings))
        self.assertEqual({r["id"]: r["assessment"]["status"] for r in run.requirements}["DEMO-01"], "addressed")
        _system, payload = model.payloads[0]
        self.assertEqual([item["requirement_id"] for item in payload["answered_requirements"]], list(ANSWERS))
        self.assertNotIn("confidence", json.dumps(run.view()).lower())
        self.assertEqual(run.missing_fields, [])
        self.assertEqual(run.readiness(), "flags_open")

    async def test_unanswered_requirements_are_not_sent_to_the_model(self):
        model = FakeModel(lambda payload: {"assessments": [assessment("DEMO-01", "addressed", "Foundations first")]})
        vendor = Document("r.docx", fill_vendor(self.template.content, {"DEMO-01": ANSWERS["DEMO-01"]}, fill_rest=False))
        run = await self.run_review(self.service(model), vendor=vendor)
        self.assertEqual([i["requirement_id"] for i in model.payloads[0][1]["answered_requirements"]], ["DEMO-01"])
        self.assertEqual(sorted(f["kind"] for f in run.findings), ["missing_response"] * 3)

    async def test_model_quote_that_is_not_in_the_document_discards_all_model_output(self):
        bad = lambda payload: {"assessments": [assessment("DEMO-03", "contradicted", "A sentence the vendor never wrote")]}
        run = await self.run_review(self.service(FakeModel(bad)))
        self.assertEqual(self.stage_status(run)["model"], "complete")
        self.assertEqual(self.stage_status(run)["validate"], "failed")
        self.assertEqual([f["kind"] for f in run.findings], ["model_unavailable"])
        self.assertTrue(all(r["assessment"] is None for r in run.requirements))
        self.assertEqual(run.status, "awaiting_reviewer")

    async def test_model_failure_keeps_deterministic_results_and_asks_you_to_check(self):
        run = await self.run_review(self.service(FakeModel(error=FoundryInvocationError("provider body with secret"))))
        self.assertEqual(self.stage_status(run)["model"], "failed")
        self.assertEqual([f["kind"] for f in run.findings], ["model_unavailable"])
        self.assertNotIn("secret", json.dumps(run.view()))

    async def test_unconfigured_or_disabled_model_is_skipped_visibly(self):
        run = await self.run_review(self.service(FakeModel(configured=False)))
        self.assertEqual(self.stage_status(run)["model"], "skipped")
        self.assertEqual([f["kind"] for f in run.findings], ["model_unavailable"])
        run = await self.run_review(self.service(FakeModel()), use_model=False)
        self.assertEqual(self.stage_status(run)["model"], "skipped")
        self.assertEqual(run.findings, [])
        self.assertEqual(run.readiness(), "reviewed")

    async def test_buyer_version_drift_is_flagged_and_blocks_the_model(self):
        model = FakeModel(mixed_result)
        buyer = Document("buyer-v2.docx", change_buyer_requirement(self.buyer.content, "DEMO-02", "Provide a new acceptance plan."))
        run = await self.run_review(self.service(model), buyer=buyer)
        self.assertIn("requirement_text_changed", [f["kind"] for f in run.findings])
        self.assertEqual(model.payloads, [])
        self.assertEqual(self.stage_status(run)["model"], "skipped")
        self.assertIn("deterministic checks", next(s for s in run.stages if s["key"] == "model")["detail"])

    async def test_response_prepared_for_another_project_is_flagged_and_blocks_the_model(self):
        model = FakeModel(mixed_result)
        other_vendor = Document("other.docx", fill_vendor(library_document(OTHER_PROJECT, "vendor-response").content))
        run = await self.run_review(self.service(model), vendor=other_vendor)
        kinds = {f["kind"] for f in run.findings}
        self.assertTrue({"project_mismatch", "buyer_rfp_mismatch"} <= kinds)
        self.assertEqual(model.payloads, [])

    async def test_identical_files_and_missing_matrix_rows_are_blocking(self):
        run = await self.run_review(self.service(), buyer=self.buyer, vendor=Document("same.docx", self.buyer.content))
        self.assertIn("documents_identical", [f["kind"] for f in run.findings])
        self.assertFalse(next(f for f in run.findings if f["kind"] == "documents_identical")["can_accept"])

    async def test_unreadable_document_fails_the_extract_stage_without_leaking_details(self):
        service = self.service()
        run = await self.run_review(service, vendor=Document("bad.docx", b"PK not really a docx"))
        self.assertEqual(run.status, "failed")
        self.assertEqual(self.stage_status(run)["extract"], "failed")
        self.assertEqual(run.error, "Could not read the supplied Word document.")

    def test_assessment_validation_fills_gaps_and_rejects_bad_shapes(self):
        text = "Vendor says the works finish in 18 months."
        result = validate_assessments({"assessments": []}, {"A-1"}, text)
        self.assertEqual(result[0]["status"], "not_assessed")
        for item in (
            assessment("A-2", "addressed", "18 months"),
            assessment("A-1", "great", "18 months"),
            assessment("A-1", "addressed", ""),
            assessment("A-1", "addressed", "18 months", ""),
            {**assessment("A-1", "addressed", "18 months"), "confidence": 0.9, "reason": 5},
        ):
            with self.assertRaises(FoundryInvocationError):
                validate_assessments({"assessments": [item]}, {"A-1"}, text)
        with self.assertRaises(FoundryInvocationError):
            validate_assessments({"assessments": [assessment("A-1", "addressed", "18 months")] * 2}, {"A-1"}, text)
        self.assertEqual(validate_assessments({"assessments": [assessment("A-1", "not_addressed", "")]}, {"A-1"}, text)[0]["status"], "not_addressed")

    def test_doctype_declarations_are_rejected(self):
        evil = edit_docx(self.template.content, lambda document: None)
        import zipfile
        source, target = zipfile.ZipFile(io.BytesIO(evil)), io.BytesIO()
        with zipfile.ZipFile(target, "w") as output:
            for item in source.infolist():
                data = source.read(item.filename)
                if item.filename == "word/document.xml":
                    data = b'<!DOCTYPE x [<!ENTITY a "b">]>' + data
                output.writestr(item, data)
        with self.assertRaises(TemplateCheckError):
            extract_docx(target.getvalue())


class LedgerAndOutputTests(ReviewTestCase):
    async def test_only_the_reviewer_resolves_and_history_keeps_the_original_finding(self):
        service = self.service(FakeModel(mixed_result))
        run = await self.run_review(service)
        original = json.loads(json.dumps(run.findings[0]))
        finding_id = run.findings[0]["id"]
        service.decide(run.id, finding_id, "accepted", "Checked the cited annex myself.")
        service.decide(run.id, finding_id, "needs_revision", "Annex is the wrong version.")
        finding = run.findings[0]
        self.assertEqual([d["decision"] for d in finding["decisions"]], ["accepted", "needs_revision"])
        self.assertTrue(all(d["reviewer"] == "local-reviewer" and d["reason"] for d in finding["decisions"]))
        for key in ("id", "kind", "requirement_id", "status", "reason", "quote", "source"):
            self.assertEqual(finding[key], original[key])
        with self.assertRaises(ReviewError) as error:
            service.decide(run.id, "F999", "accepted", "No such finding.")
        self.assertEqual(error.exception.status_code, 404)

    async def test_blank_fields_cannot_be_accepted_and_readiness_needs_every_flag_resolved(self):
        service = self.service(FakeModel(mixed_result))
        blank = await self.run_review(service, vendor=self.template)
        with self.assertRaises(ReviewError) as error:
            service.decide(blank.id, blank.findings[0]["id"], "accepted", "Skip it anyway.")
        self.assertEqual(error.exception.status_code, 409)
        run = await self.run_review(service)
        self.assertEqual(run.readiness(), "flags_open")
        for finding in run.findings:
            service.decide(run.id, finding["id"], "accepted", "Reviewed the answer and evidence.")
        self.assertEqual(run.readiness(), "reviewed")

    async def test_save_writes_a_new_docx_and_record_without_touching_the_inputs(self):
        service = self.service(FakeModel(mixed_result))
        vendor_bytes = fill_vendor(self.template.content, fill_rest=False)
        vendor = Document("Acme response (edited).docx", vendor_bytes)
        run = await self.run_review(service, vendor=vendor)
        service.decide(run.id, run.findings[0]["id"], "needs_revision", "Needs a source reference.")
        before = (hashlib.sha256(vendor_bytes).hexdigest(), self.buyer.sha256, self.template.sha256)
        await service.finalize(run.id)
        self.assertEqual(run.status, "completed")
        self.assertEqual(self.stage_status(run)["save"], "complete")
        docx_path, record_path = run.outputs["reviewed-docx"], run.outputs["record"]
        self.assertTrue(docx_path.is_relative_to(Path(self.tmp.name)))
        self.assertEqual(docx_path.name, "Acme_response__edited_-reviewed.docx")
        self.assertEqual(before, (hashlib.sha256(vendor_bytes).hexdigest(), self.buyer.sha256, library_document(PROJECT, "vendor-response").sha256))
        text = extract_docx(docx_path.read_bytes())
        self.assertIn(ANSWERS["DEMO-01"], text)
        self.assertIn("Review notes (generated draft)", text)
        self.assertIn("Unfilled fields to complete", text)
        self.assertIn("legal bidder name", text)
        self.assertIn("needs_revision: Needs a source reference.", text)
        record = json.loads(record_path.read_text(encoding="utf-8"))
        self.assertEqual(record["status"], "completed")
        self.assertEqual(record["findings"][0]["decisions"][0]["reason"], "Needs a source reference.")
        self.assertEqual(record["findings"][0]["status"], run.findings[0]["status"])
        self.assertEqual(len(record["documents"]), 2)
        with self.assertRaises(ReviewError):
            await service.finalize(run.id)
        with self.assertRaises(ReviewError):
            service.decide(run.id, run.findings[0]["id"], "accepted", "Too late now.")

    async def test_draft_is_saved_even_when_fields_are_missing(self):
        service = self.service()
        run = await self.run_review(service, vendor=self.template)
        await service.finalize(run.id)
        self.assertEqual(run.readiness(), "incomplete")
        self.assertIn("DEMO-01: response and source document/version/page", extract_docx(run.outputs["reviewed-docx"].read_bytes()))

    async def test_finalize_before_analysis_finishes_is_refused(self):
        service = self.service()
        run = service.start(self.buyer, self.template, "test", False)
        with self.assertRaises(ReviewError):
            await service.finalize(run.id)
        await asyncio.gather(*service.tasks)


class ApiTests(ReviewTestCase):
    async def asyncSetUp(self):
        self.service_under_test = self.service(FakeModel(mixed_result))
        original, review_api.service = review_api.service, self.service_under_test
        self.addCleanup(setattr, review_api, "service", original)
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1")
        self.addAsyncCleanup(self.client.aclose)

    async def poll(self, run_id):
        for _ in range(100):
            body = (await self.client.get(f"/api/rfp/review/runs/{run_id}")).json()
            if body["status"] not in {"running"}:
                return body
            await asyncio.sleep(0.02)
        self.fail("run did not finish")

    async def test_library_lists_ten_projects(self):
        response = await self.client.get("/api/rfp/review/library")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 10)

    async def test_upload_review_decide_save_and_download(self):
        encoded = base64.b64encode(fill_vendor(self.template.content)).decode()
        response = await self.client.post("/api/rfp/review/runs", json={
            "buyer_project_id": PROJECT, "vendor_docx_base64": encoded, "vendor_filename": "C:\\Users\\me\\resp.docx"})
        self.assertEqual(response.status_code, 202, response.text)
        run_id = response.json()["id"]
        self.assertEqual(response.json()["stages"][0]["key"], "intake")
        body = await self.poll(run_id)
        self.assertEqual(body["status"], "awaiting_reviewer")
        self.assertEqual(body["documents"][1]["name"], "resp.docx")
        self.assertEqual((await self.client.get(f"/api/rfp/review/runs/{run_id}/files/record")).status_code, 404)
        finding_id = body["findings"][0]["id"]
        decided = await self.client.put(f"/api/rfp/review/runs/{run_id}/findings/{finding_id}/decision",
                                        json={"decision": "accepted", "reason": "Verified against annex."})
        self.assertEqual(decided.json()["findings"][0]["resolution"], "accepted")
        saved = await self.client.post(f"/api/rfp/review/runs/{run_id}/save")
        self.assertEqual(saved.json()["status"], "completed")
        download = await self.client.get(f"/api/rfp/review/runs/{run_id}/files/reviewed-docx")
        self.assertEqual(download.status_code, 200)
        self.assertIn("Review notes", extract_docx(download.content))
        self.assertNotIn(self.tmp.name, json.dumps(saved.json()))

    async def test_invalid_requests_are_rejected(self):
        post = lambda body: self.client.post("/api/rfp/review/runs", json=body)
        self.assertEqual((await post({})).status_code, 422)
        self.assertEqual((await post({"buyer_project_id": PROJECT, "vendor_docx_base64": "not base64!!"})).status_code, 422)
        notzip = base64.b64encode(b"hello").decode()
        self.assertEqual((await post({"buyer_project_id": PROJECT, "vendor_docx_base64": notzip})).status_code, 422)
        self.assertEqual((await post({"buyer_project_id": "../../etc", "vendor_project_id": PROJECT})).status_code, 422)
        self.assertEqual((await post({"buyer_project_id": "P000000", "vendor_project_id": PROJECT})).status_code, 404)
        self.assertEqual((await post({"buyer_project_id": PROJECT, "vendor_project_id": PROJECT, "extra": 1})).status_code, 422)
        self.assertEqual((await self.client.get("/api/rfp/review/runs/nope")).status_code, 404)
        self.assertEqual((await self.client.get("/api/rfp/review/runs/nope/files/other")).status_code, 422)
        self.assertEqual((await self.client.put("/api/rfp/review/runs/x/findings/F001/decision",
                                                json={"decision": "accepted", "reason": "x"})).status_code, 422)


if __name__ == "__main__":
    unittest.main()
