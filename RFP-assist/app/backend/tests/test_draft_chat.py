import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from docx import Document as WordDocument
from httpx import ASGITransport, AsyncClient

import review_api
from draft_chat import DraftChatService
from foundry_model import FoundryInvocationError
from main import app
from response_review import ReviewService, extract_docx, parse_requirements, extract_tables

PROJECT = "P131558"


class FakeModel:
    def __init__(self, *, configured=True, invalid=False):
        self.configured, self.invalid, self.payloads = configured, invalid, []

    def status(self):
        return {"configured": self.configured, "deployment": "fake-deployment"}

    async def complete_json(self, system, payload):
        self.payloads.append((system, payload))
        if "You review one vendor response" in system:
            return {"assessments": [
                {"requirement_id": row["requirement_id"], "status": "addressed",
                 "quote": row["vendor_answer"][:300], "reason": "The synthetic response contains a related answer."}
                for row in payload["answered_requirements"]
            ]}
        if self.invalid:
            return {"reply": "Not valid", "proposal": {"field_id": "DEMO-99", "text": "Invented"}}
        field = payload["current_field"]
        text = payload["conversation"][-1]["text"]
        if "weather" in text.lower() or "foundations" in text.lower():
            return {"reply": "I can phrase that from the information you supplied. Please confirm or revise the proposed wording.",
                    "proposal": {"field_id": field["id"], "text": "The crew will sequence foundation works around the stated weather constraints."}}
        return {"reply": f"For {field['id']}, please share the facts and evidence you want included. You can ask what the RFP is requesting.", "proposal": None}


class DraftChatTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.model = FakeModel()
        self.review = ReviewService(self.model, Path(self.tmp.name))
        self.service = DraftChatService(self.model, self.review, Path(self.tmp.name))

    async def test_starts_with_a_conversation_and_not_a_field_form(self):
        session = self.service.start(PROJECT)
        self.assertIn("one field at a time", session.messages[0]["text"])
        self.assertEqual(session.fields[0]["id"], "DEMO-01")
        self.assertEqual(session.view()["missing_count"], len(session.fields))
        self.assertEqual(session.stages[2]["status"], "waiting")
        self.assertEqual(session.stages[2]["actor"], "azure_openai")

    async def test_model_proposes_wording_but_only_user_confirmation_inserts_it(self):
        session = self.service.start(PROJECT)
        await self.service.message(session.id, "Our crew will start foundations, and we must work around rainy season. See our site plan.")
        self.assertEqual(session.fields[0]["state"], "open")
        self.assertEqual(session.pending_proposal["field_id"], "DEMO-01")
        before = extract_docx(session.document_bytes())
        self.assertIn("[PROJECT INPUT REQUIRED: response and source document/version/page]", before)
        await self.service.message(session.id, "Yes, use this wording.")
        self.assertEqual(session.fields[0]["state"], "confirmed")
        after = extract_docx(session.document_bytes())
        self.assertIn("The crew will sequence foundation works around the stated weather constraints.", after)
        marker = "[PROJECT INPUT REQUIRED: response and source document/version/page]"
        self.assertEqual(after.count(marker), before.count(marker) - 1)
        self.assertEqual(len(self.model.payloads), 1)
        self.assertIn("Never invent", self.model.payloads[0][0])

    async def test_revision_remains_conversational_and_skip_leaves_a_blank(self):
        session = self.service.start(PROJECT)
        await self.service.message(session.id, "Our crew works around weather and builds foundations first.")
        await self.service.message(session.id, "Revise that to include a source reference.")
        self.assertIsNone(session.pending_proposal)
        self.assertEqual(session.fields[0]["state"], "open")
        await self.service.message(session.id, "We will build foundations first, citing the site plan.")
        self.assertIsNotNone(session.pending_proposal)
        await self.service.message(session.id, "Skip this field and leave it blank.")
        self.assertEqual(session.fields[0]["state"], "skipped")
        self.assertIn("[PROJECT INPUT REQUIRED: response and source document/version/page]", extract_docx(session.document_bytes()))

    async def test_unavailable_model_returns_clear_message_and_keeps_user_message(self):
        model = FakeModel(configured=False)
        service = DraftChatService(model, ReviewService(model), Path(self.tmp.name))
        session = service.start(PROJECT)
        await service.message(session.id, "Please help me draft this requirement.")
        self.assertEqual(session.error, "Azure OpenAI is not configured.")
        self.assertEqual(session.messages[-1]["role"], "assistant")
        self.assertIn("ignored .env", session.messages[-1]["text"])

    async def test_invalid_model_proposal_is_discarded(self):
        model = FakeModel(invalid=True)
        service = DraftChatService(model, ReviewService(model), Path(self.tmp.name))
        session = service.start(PROJECT)
        await service.message(session.id, "Our crew will build foundations first.")
        self.assertIsNone(session.pending_proposal)
        self.assertIn("could not produce a valid", session.error)

    async def test_saving_writes_new_docx_and_conversation_record(self):
        session = self.service.start(PROJECT)
        original = session.template.sha256
        await self.service.message(session.id, "Our crew will build foundations first around the rainy season.")
        await self.service.message(session.id, "yes")
        await self.service.save(session.id)
        self.assertEqual(session.status, "saved")
        output = session.saved["draft"]
        self.assertTrue(output.exists())
        self.assertIn("The crew will sequence foundation works", extract_docx(output.read_bytes()))
        self.assertEqual(session.template.sha256, original)
        record = json.loads(session.saved["conversation"].read_text(encoding="utf-8"))
        self.assertEqual(record["readiness"], "incomplete")
        self.assertIn("not independently verified", record["advisory"])

    async def test_review_examples_are_readable_and_keep_their_expected_behavior(self):
        examples = self.service.examples()
        self.assertEqual({row["id"] for row in examples}, {
            "synthetic-supported", "synthetic-unsupported", "synthetic-incomplete"})
        for entry in examples:
            document, metadata = self.service.example_document(entry["id"])
            self.assertEqual(metadata["expected_behavior"], entry["expected_behavior"])
            self.assertIn("SYNTHETIC TEST DRAFT", extract_docx(document.content))
        supported, _ = self.service.example_document("synthetic-supported")
        buyer = self.service.start(PROJECT).buyer
        run = self.review.start(buyer, supported, "synthetic supported", False)
        await asyncio.gather(*self.review.tasks)
        self.assertEqual(run.status, "awaiting_reviewer")
        self.assertFalse(any(f["kind"] == "missing_response" for f in run.findings))
        self.assertEqual(run.missing_fields, [])

    async def test_incomplete_synthetic_example_still_has_two_model_eligible_answers(self):
        document, _ = self.service.example_document("synthetic-incomplete")
        buyer = self.service.start(PROJECT).buyer
        run = self.review.start(buyer, document, "synthetic incomplete", True)
        await asyncio.gather(*self.review.tasks)
        self.assertEqual(run.status, "awaiting_reviewer")
        self.assertFalse(run.mismatch)
        self.assertEqual([row["id"] for row in run.requirements if row["response_state"] == "answered"], ["DEMO-01", "DEMO-02"])
        self.assertEqual(self.model.payloads[-1][1]["answered_requirements"][0]["requirement_id"], "DEMO-01")


class DraftApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        model = FakeModel()
        original = review_api.drafts
        review_api.drafts = DraftChatService(model, ReviewService(model, Path(self.tmp.name)), Path(self.tmp.name))
        self.addCleanup(setattr, review_api, "drafts", original)
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1")
        self.addAsyncCleanup(self.client.aclose)

    async def test_chat_api_start_message_confirm_check_save_and_download(self):
        created = await self.client.post("/api/rfp/review/drafts", json={"project_id": PROJECT})
        self.assertEqual(created.status_code, 201, created.text)
        draft_id = created.json()["id"]
        self.assertTrue(created.json()["messages"][0]["text"])
        message = await self.client.post(f"/api/rfp/review/drafts/{draft_id}/messages", json={"text": "Our crew will build foundations first, working around the rainy season."})
        self.assertEqual(message.status_code, 200, message.text)
        self.assertIsNotNone(message.json()["pending_proposal"])
        confirm = await self.client.post(f"/api/rfp/review/drafts/{draft_id}/messages", json={"text": "yes"})
        self.assertEqual(confirm.json()["fields"][0]["state"], "confirmed")
        check = await self.client.post(f"/api/rfp/review/drafts/{draft_id}/check", json={"use_model": False})
        self.assertEqual(check.status_code, 202, check.text)
        self.assertEqual(check.json()["review"]["status"], "running")
        await asyncio.gather(*review_api.drafts.review_service.tasks)
        save = await self.client.post(f"/api/rfp/review/drafts/{draft_id}/save")
        self.assertEqual(save.status_code, 200, save.text)
        self.assertEqual(save.json()["status"], "saved")
        download = await self.client.get(f"/api/rfp/review/drafts/{draft_id}/files/draft")
        self.assertEqual(download.status_code, 200)
        self.assertIn("The crew will sequence foundation works", extract_docx(download.content))

    async def test_status_and_synthetic_examples_routes(self):
        status = await self.client.get("/api/rfp/review/status")
        self.assertEqual(status.status_code, 200)
        self.assertIn("configured", status.json())
        examples = await self.client.get("/api/rfp/review/examples")
        self.assertEqual(examples.status_code, 200)
        self.assertEqual(len(examples.json()), 3)

    async def test_invalid_and_unknown_draft_requests_are_rejected(self):
        self.assertEqual((await self.client.post("/api/rfp/review/drafts", json={"project_id": "bad"})).status_code, 422)
        self.assertEqual((await self.client.get("/api/rfp/review/drafts/unknown")).status_code, 404)
        started = await self.client.post("/api/rfp/review/drafts", json={"project_id": PROJECT})
        draft_id = started.json()["id"]
        self.assertEqual((await self.client.post(f"/api/rfp/review/drafts/{draft_id}/messages", json={"text": " "})).status_code, 422)
        self.assertEqual((await self.client.get(f"/api/rfp/review/drafts/{draft_id}/files/draft")).status_code, 404)


if __name__ == "__main__":
    unittest.main()
