import hashlib
import tempfile
import unittest
from collections import Counter
from io import BytesIO
from pathlib import Path

from docx import Document

from build_country_templates import DISCLAIMER, build, load_projects


class CountryTemplateTests(unittest.TestCase):
    def test_paired_documents_and_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            records = build(output)
            self.assertEqual(len(list(output.rglob("*.docx"))), 20)
            self.assertEqual(Counter((r["country_code"], r["role"]) for r in records), {
                (country, role): 5 for country in ("IND", "VNM") for role in ("buyer-rfp", "vendor-response")
            })
            projects = {p["project_id"]: p for p in load_projects()}
            buyers = {r["template_id"]: r for r in records if r["role"] == "buyer-rfp"}
            for record in records:
                with self.subTest(template=record["template_id"]):
                    project = projects[record["project_id"]]
                    content = (output / record["local_path"]).read_bytes()
                    doc = Document(BytesIO(content))
                    text = "\n".join(p.text for p in doc.paragraphs)
                    self.assertIn(DISCLAIMER, text)
                    self.assertIn(record["source"]["url"], text)
                    self.assertIn(project["title"], text)
                    self.assertEqual(record["country_code"], project["country_code"])
                    self.assertEqual(hashlib.sha256(content).hexdigest(), record["content_sha256"])
                    self.assertIn("PROJECT INPUT REQUIRED", text)
                    if record["role"] == "vendor-response":
                        buyer = buyers[record["paired_buyer_id"]]
                        self.assertEqual(buyer["project_id"], record["project_id"])
                        self.assertIn(project["approach"], text)
                        buyer_requirements = Document(output / buyer["local_path"]).tables[-1]
                        self.assertEqual(
                            [[cell.text for cell in row.cells[:2]] for row in doc.tables[0].rows[1:]],
                            [[cell.text for cell in row.cells] for row in buyer_requirements.rows[1:]],
                        )
            self.assertEqual(build(output), records)

    def test_round_trip_user_edit_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            record = build(output)[1]
            path = output / record["local_path"]
            original = Document(path)
            original.tables[0].cell(1, 2).text = "Evidence: technical appendix, page 2."
            original.save(path)
            edited = path.read_bytes()
            self.assertEqual(Document(path).tables[0].cell(1, 2).text, "Evidence: technical appendix, page 2.")
            with self.assertRaises(FileExistsError):
                build(output)
            self.assertEqual(path.read_bytes(), edited)