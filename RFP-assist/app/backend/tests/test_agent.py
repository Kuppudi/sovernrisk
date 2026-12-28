import unittest
from uuid import uuid4
from zipfile import ZipFile
from io import BytesIO
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient

from main import app


class AgentApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1")
        self.addAsyncCleanup(self.client.aclose)

    async def turn(self, message, **fields):
        response = await self.client.post("/api/rfp/agent/turn", json={"message": message, **fields})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    async def test_create_template_links_to_the_versioned_word_file(self):
        result = await self.turn("Find a reusable highway template for Viet Nam.")
        self.assertEqual((result["intent"], result["status"]), ("create_template", "completed"))
        template = result["template"]
        self.assertEqual((template["country_code"], template["template_id"], template["version"]), ("VNM", "northbank-civil", 1))
        self.assertTrue(template["fictional"])
        self.assertIn("5. Bill of quantities", result["artifact"]["section_titles"])
        response = await self.client.get(template["download_path"])
        self.assertEqual(response.status_code, 200)
        with ZipFile(BytesIO(response.content)) as document:
            self.assertIn(b"Northbank Road and Drainage Works", document.read("word/document.xml"))

    async def test_draft_uses_only_supplied_project_facts(self):
        result = await self.turn(
            "Prepare the solicitation from this project description.",
            intent="draft_rfp", country_code="VNM", category="civil_works",
            project_name="Lot 2 Access Road", project_description="Resurface the access road and replace three culverts.",
            draft_sections={"schedule": "Allow 100 calendar days from notice to proceed."},
        )
        self.assertEqual(result["status"], "completed")
        artifact = result["artifact"]
        self.assertEqual(artifact["kind"], "draft")
        self.assertEqual(artifact["sections"]["project"], "Lot 2 Access Road")
        self.assertIn("three culverts", artifact["sections"]["scope"])
        self.assertEqual(artifact["sections"]["schedule"], "Allow 100 calendar days from notice to proceed.")
        self.assertIn("evaluation", artifact["unresolved_sections"])
        self.assertNotIn("schedule", artifact["unresolved_sections"])
        self.assertNotIn("Northbank", artifact["sections"]["scope"])

    async def test_draft_accepts_context_from_other_agent_tools(self):
        class FakeFiller:
            async def fill(self, *, sections, **kwargs):
                self.context = list(kwargs["tool_context"])
                sections["schedule"] = "Allow 100 calendar days. [NEEDS INPUT: proposal deadline]"
                return sections, {"schedule": ["plan-123"]}

        filler = FakeFiller()
        with patch("agent.template_filler", filler):
            result = await self.turn(
                "Prepare the RFP using the project information.",
                intent="draft_rfp", country_code="VNM", category="civil_works",
                project_name="Lot 2 Access Road", project_description="Replace three culverts.",
                agent_context=[{"agent": "project_planner", "source_id": "plan-123", "data": {"days": 100}}],
            )
        self.assertEqual(result["status"], "completed")
        self.assertEqual(
            result["artifact"]["sections"]["schedule"],
            "Allow 100 calendar days. [NEEDS INPUT: proposal deadline]",
        )
        self.assertIn("schedule", result["artifact"]["unresolved_sections"])
        self.assertEqual(result["artifact"]["section_sources"], {"schedule": ["plan-123"]})
        self.assertEqual(filler.context[0]["agent"], "project_planner")

    async def test_agent_status_does_not_expose_secrets(self):
        response = await self.client.get("/api/rfp/agent/status")
        self.assertEqual(response.status_code, 200)
        status = response.json()
        self.assertIn("template_finder", status["agents"])
        self.assertIn("template_filler", status["agents"])
        self.assertIn("api_key_present", status["foundry"])
        self.assertNotIn("api_key_value", status["foundry"])

    async def test_revision_increments_the_version_and_returns_the_change(self):
        initial = await self.turn("Create a reusable template for building renovation in the Philippines.")
        conversation_id = initial["conversation_id"]
        revision = await self.turn("Revise the scope.", conversation_id=conversation_id, section="scope")
        self.assertEqual(revision["waiting_for"], "replacement_text")
        result = await self.turn("Renovate the lobby in two phases.", conversation_id=conversation_id)
        self.assertEqual(result["intent"], "revision")
        self.assertEqual(result["artifact"]["template"]["template_id"], "alder-renovation")
        self.assertEqual(result["artifact"]["artifact_id"], initial["artifact"]["artifact_id"])
        self.assertEqual(result["artifact"]["version"], 2)
        self.assertEqual(result["change"]["updated"], "Renovate the lobby in two phases.")
        self.assertNotIn("scope", result["artifact"]["unresolved_sections"])

    async def test_research_returns_actual_sample_text_and_citation(self):
        result = await self.turn("When are proposals due for electrical works in Indonesia?")
        self.assertEqual((result["intent"], result["status"]), ("research_question", "completed"))
        citation = result["citations"][0]
        self.assertEqual(citation["template_id"], "harborpoint-electrical")
        self.assertEqual(citation["section"], "2. Procurement timetable")
        self.assertIn("February 24, 2027, 3:00 p.m.", citation["excerpt"])
        unknown = await self.turn("What is the bid security for a road RFP in Vietnam?")
        self.assertEqual(unknown["citations"], [])
        self.assertIn("couldn't confirm", unknown["message"])

    async def test_general_chat_does_not_select_a_template(self):
        for message in ("Hello!", "How are you?"):
            result = await self.turn(message)
            self.assertEqual((result["intent"], result["status"]), ("general_chat", "completed"))
            self.assertIsNone(result["template"])

    async def test_clarifies_multiple_times_then_resumes_the_draft(self):
        result = await self.turn("Make me an RFP")
        conversation_id = result["conversation_id"]
        self.assertEqual(result["waiting_for"], "intent")
        self.assertIsNone(result["intent"])

        result = await self.turn("A draft RFP", conversation_id=conversation_id)
        self.assertEqual((result["intent"], result["waiting_for"]), ("draft_rfp", "country_code"))
        result = await self.turn("VNM", conversation_id=conversation_id)
        self.assertEqual(result["waiting_for"], "category")
        result = await self.turn("road works", conversation_id=conversation_id)
        self.assertEqual((result["template"]["template_id"], result["waiting_for"]), ("northbank-civil", "project_name"))
        result = await self.turn("East Canal Access Road", conversation_id=conversation_id)
        self.assertEqual(result["waiting_for"], "project_description")
        result = await self.turn("Replace the drain, using the Philippines project as a reference.", conversation_id=conversation_id)
        self.assertEqual((result["status"], result["waiting_for"]), ("completed", None))
        self.assertEqual(result["artifact"]["sections"]["project"], "East Canal Access Road")
        self.assertEqual(result["template"]["country_code"], "VNM")

    async def test_clarification_can_reroute_to_a_different_intent(self):
        current = await self.turn("Draft an RFP for highway works in Vietnam.")
        self.assertEqual(current["waiting_for"], "project_name")
        current = await self.turn(
            "I want a reusable template for electrical works in Indonesia instead.",
            conversation_id=current["conversation_id"],
        )
        self.assertEqual((current["intent"], current["status"]), ("create_template", "completed"))
        self.assertEqual(current["template"]["template_id"], "harborpoint-electrical")

    async def test_missing_graph_match_does_not_fall_back_to_another_country(self):
        result = await self.turn("Find a road template for Malaysia.", intent="create_template",
                                 country_code="MYS", category="civil_works")
        self.assertEqual(result["status"], "template_unavailable")
        self.assertIsNone(result["template"])
        result = await self.turn("VNM", conversation_id=result["conversation_id"])
        self.assertEqual(result["template"]["country_code"], "VNM")

    async def test_unknown_conversation_and_template_version_are_rejected(self):
        response = await self.client.post("/api/rfp/agent/turn", json={"message": "Hello", "conversation_id": str(uuid4())})
        self.assertEqual(response.status_code, 404)
        response = await self.client.get("/api/rfp/agent/templates/northbank-civil/versions/2")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
