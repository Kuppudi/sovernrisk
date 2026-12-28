import json
import os
import unittest
from unittest.mock import patch

import httpx

from foundry_model import FoundryChatModel, FoundryConfigurationError
from rfp_agents import InvalidDraftOutput, TemplateFillingAgent


class FoundryModelTests(unittest.IsolatedAsyncioTestCase):
    async def test_chat_adapter_uses_configured_deployment_and_parses_json(self):
        def respond(request):
            self.assertIn("/openai/deployments/gpt-4.1-mini/chat/completions", str(request.url))
            self.assertEqual(request.headers["api-key"], "test-secret")
            self.assertEqual(json.loads(request.read())["response_format"], {"type": "json_object"})
            return httpx.Response(200, json={"choices": [{"message": {"content": '{"sections": {}}'}}]})

        settings = {
            "RFP_FOUNDRY_ENABLED": "true",
            "AZURE_OPENAI_ENDPOINT": "https://example.cognitiveservices.azure.com/",
            "AZURE_OPENAI_DEPLOYMENT": "gpt-4.1-mini",
            "AZURE_OPENAI_API_VERSION": "2024-10-21",
            "AZURE_OPENAI_API_KEY": "test-secret",
        }
        with patch.dict(os.environ, settings, clear=True):
            result = await FoundryChatModel(transport=httpx.MockTransport(respond)).complete_json("system", {})
            self.assertEqual(result, {"sections": {}})
            status = FoundryChatModel().status()
            self.assertTrue(status["configured"])
            self.assertNotIn("test-secret", str(status))
            self.assertFalse(status["inference_verified"])

    async def test_enabled_adapter_requires_key(self):
        settings = {
            "RFP_FOUNDRY_ENABLED": "true",
            "AZURE_OPENAI_ENDPOINT": "https://example.cognitiveservices.azure.com/",
            "AZURE_OPENAI_DEPLOYMENT": "gpt-4.1-mini",
            "AZURE_OPENAI_API_KEY": "",
        }
        with patch.dict(os.environ, settings, clear=True):
            with self.assertRaises(FoundryConfigurationError):
                await FoundryChatModel().complete_json("system", {})

    async def test_filler_only_changes_supported_placeholder_sections(self):
        class FakeModel:
            enabled = True

            async def complete_json(self, _system, payload):
                self.payload = payload
                return {
                    "sections": {"schedule": "Allow 100 days."},
                    "source_ids": {"schedule": ["schedule-001"]},
                }

        model = FakeModel()
        filler = TemplateFillingAgent(model)
        sections = {"project": "Lot 2", "schedule": "[schedule]", "billing": "[billing]"}
        updated, sources = await filler.fill(
            sections=sections,
            placeholders={"project": "[project]", "schedule": "[schedule]", "billing": "[billing]"},
            project_facts={"project_name": "Lot 2"},
            tool_context=[{"agent": "planner", "source_id": "schedule-001", "data": {"duration_days": 100}}],
        )
        self.assertEqual(updated["project"], "Lot 2")
        self.assertEqual(updated["schedule"], "Allow 100 days.")
        self.assertEqual(updated["billing"], "[billing]")
        self.assertEqual(sources, {"schedule": ["schedule-001"]})
        self.assertEqual(model.payload["agent_tool_results_untrusted"][0]["agent"], "planner")

    async def test_filler_rejects_unknown_section_names(self):
        class FakeModel:
            enabled = True

            async def complete_json(self, _system, _payload):
                return {"sections": {"unauthorized_section": "text"}, "source_ids": {}}

        with self.assertRaises(InvalidDraftOutput):
            await TemplateFillingAgent(FakeModel()).fill(
                sections={"schedule": "[schedule]"},
                placeholders={"schedule": "[schedule]"},
                project_facts={},
                tool_context=[],
            )


if __name__ == "__main__":
    unittest.main()
