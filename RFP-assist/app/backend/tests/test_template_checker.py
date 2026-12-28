import json
import shutil
import tempfile
import unittest
from pathlib import Path

from foundry_model import FoundryInvocationError
from template_checker import CountryTemplateChecker, TemplateCheckError, _validated_llm_review

REPO_ROOT = Path(__file__).resolve().parents[4]
ARTIFACT_ROOT = REPO_ROOT / "RFP-assist" / "app" / "artifacts"


class FakeModel:
    def __init__(self, response=None):
        self.response = response or {"summary": "The catalog identity is present; demo scope is not independently sourced.", "findings": []}
        self.payloads = []

    def status(self):
        return {"configured": True, "deployment": "test-deployment"}

    async def complete_json(self, system, payload):
        self.payloads.append((system, payload))
        return self.response


class TemplateCheckerTests(unittest.IsolatedAsyncioTestCase):
    async def test_static_review_validates_all_twenty_documents_and_lists_blanks(self):
        report = await CountryTemplateChecker(FakeModel()).check_library(ARTIFACT_ROOT)
        self.assertEqual(report["document_count"], 20)
        self.assertEqual(report["project_pair_count"], 10)
        self.assertEqual(report["unfilled_field_count"], 170)
        self.assertEqual(report["deterministic_checks_total"], 190)
        self.assertEqual(report["deterministic_checks_passed"], 190)
        self.assertEqual(report["overall_status"], "passed")
        self.assertEqual(report["readiness"], "incomplete_templates_have_missing_fields")
        self.assertIsNone(report["model_used"])
        for pair in report["pairs"]:
            self.assertTrue(pair["requires_human_review"])
            self.assertTrue(pair["missing_fields"]["buyer-rfp"])
            self.assertTrue(pair["missing_fields"]["vendor-response"])
            self.assertIn("DEMO-04: response and source document/version/page", pair["missing_fields"]["vendor-response"])
            self.assertIsNone(pair["llm_review"])

    async def test_live_mode_uses_existing_chat_adapter_with_constrained_project_evidence(self):
        model = FakeModel()
        report = await CountryTemplateChecker(model).check_library(ARTIFACT_ROOT, use_llm=True)
        self.assertEqual(report["model_used"], "Azure OpenAI")
        self.assertEqual(report["deployment"], "test-deployment")
        self.assertEqual(len(model.payloads), 10)
        _system, payload = model.payloads[0]
        self.assertEqual(set(payload["authoritative_project_catalog_record"]), {
            "project_id", "country_code", "title", "approval_date",
        })
        self.assertIn("DEMO TEMPLATE", payload["document_text_untrusted"]["buyer-rfp"])
        self.assertTrue(all(pair["llm_review"]["findings"] == [] for pair in report["pairs"]))

    def test_llm_cannot_cite_nonexistent_quote_or_unknown_evidence_field(self):
        texts = {"buyer-rfp": "A supported project title.", "vendor-response": "A demo approach."}
        with self.assertRaises(FoundryInvocationError):
            _validated_llm_review({"summary": "x", "findings": [{
                "document_role": "buyer-rfp", "quote": "invented quote", "status": "not_assessed",
                "reason": "x", "evidence_fields": [],
            }]}, texts)
        with self.assertRaises(FoundryInvocationError):
            _validated_llm_review({"summary": "x", "findings": [{
                "document_role": "buyer-rfp", "quote": "supported project title", "status": "supported",
                "reason": "x", "evidence_fields": ["worldwide_search"],
            }]}, texts)

    async def test_hash_mismatch_fails_static_checks(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "artifacts"
            shutil.copytree(ARTIFACT_ROOT / "country-templates", root / "country-templates")
            shutil.copytree(ARTIFACT_ROOT / "copilot-instructions", root / "copilot-instructions")
            manifest_path = root / "country-templates" / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            changed_project = manifest[0]["project_id"]
            manifest[0]["content_sha256"] = "0" * 64
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            report = await CountryTemplateChecker(FakeModel()).check_library(root)
            changed_pair = next(pair for pair in report["pairs"] if pair["project_id"] == changed_project)
            self.assertFalse(changed_pair["deterministic_checks"]["buyer-rfp"]["hash_matches_manifest"])
            self.assertEqual(report["overall_status"], "attention_required")
            model = FakeModel()
            with self.assertRaisesRegex(TemplateCheckError, "No documents were sent"):
                await CountryTemplateChecker(model).check_library(root, use_llm=True)
            self.assertEqual(model.payloads, [])


if __name__ == "__main__":
    unittest.main()
