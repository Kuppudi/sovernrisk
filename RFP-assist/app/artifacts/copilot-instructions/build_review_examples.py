"""Build clearly synthetic DOCX samples for the local automated-review demo."""

import io
import json
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
BACKEND = Path(__file__).resolve().parents[2] / "backend"
import sys
sys.path.insert(0, str(BACKEND))
from response_review import library_document  # noqa: E402
from template_checker import PLACEHOLDER  # noqa: E402

PROJECT_ID = "P131558"
OUT = ROOT / "review-examples"
OUT.mkdir(parents=True, exist_ok=True)

SUPPORTED = {
    "DEMO-01": "Our crew will set out and cast the equipment foundations first, then install the cable routes and earthing. We will confirm outage windows and isolation boundaries with the operator before work starts; the work sequence is shown in Appendix A, section A1.",
    "DEMO-02": "We will submit the foundation inspection and acceptance record, earthing test sheet, protection-test record, and operator commissioning sign-off. The fictional sample register is in Appendix A, section A2; actual signed records would be required for a real bid.",
    "DEMO-03": "Synthetic example only: fictional project manager Mira Example and a four-person electrical crew are proposed. A fictional comparable-work register is in Appendix A, section A3. This register is illustrative and does not establish real experience or availability.",
    "DEMO-04": "Illustrative 12-month sequence: months 1–2 design and mobilization; 3–5 foundations and earthing; 6–9 equipment and cabling; 10–11 testing; 12 commissioning and handover. Weekly safety reviews and a two-week weather float are included. No exceptions are proposed in this synthetic example.",
}
UNSUPPORTED = {
    "DEMO-01": "We will complete the civil foundations before equipment installation and coordinate outage boundaries with the operator. Our sequence is summarized in this response.",
    "DEMO-02": "Acceptance will include inspection records, earthing test results, protection tests and operator sign-off. The bidder confirms these will be provided.",
    "DEMO-03": "Synthetic checker test: our fictional company has delivered 27 substations, holds five international safety awards, and employs 48 certified high-voltage engineers. No supporting record, certificate or personnel evidence is attached.",
    "DEMO-04": "We will provide a 12-month programme, weekly risk reviews and a weather contingency. No exceptions are proposed.",
}

INFO = {
    "legal bidder name, authorized signatory, solicitation version and addenda": "Synthetic demo bidder: Example Works Ltd. Authorized signatory: Demo Person (fictional). Assumed demo solicitation version 1; addenda: none provided.",
    "site-specific methodology, safety and environmental controls, resources and schedule": "Synthetic demo: isolate work areas with operator-approved permits, use task briefings and daily toolbox talks, segregate waste, and sequence work as in response DEMO-01. Confirm site conditions and permits before any real submission.",
    "verified credentials, comparable experience, staff availability and supporting evidence": "Synthetic demo only; see Appendix A, section A3. No real bidder credentials or availability are represented.",
    "confirmed milestones, assumptions, exceptions and staffing commitments": "Synthetic demo assumptions only: illustrative 12-month sequence; final milestones, staff and exceptions require bidder confirmation.",
    "commercial form, currency, taxes and prices; separate if required by solicitation": "INTENTIONALLY NOT PRICED — synthetic example. Insert only bidder-approved pricing, currency, taxes and required commercial forms.",
}


def replace_placeholders(content: bytes, answers: dict[str, str], fill_other: bool = True) -> bytes:
    document = Document(io.BytesIO(content))
    for table in document.tables:
        if table.rows and table.rows[0].cells[0].text.strip() == "Buyer ID":
            for row in table.rows[1:]:
                requirement_id = row.cells[0].text.strip()
                if requirement_id in answers:
                    row.cells[2].text = answers[requirement_id]
    seen = set()
    for paragraph in document.paragraphs:
        if PLACEHOLDER.search(paragraph.text):
            text = paragraph.text
            for match in PLACEHOLDER.finditer(paragraph.text):
                label = match.group(1).strip()
                replacement = next((value for key, value in INFO.items() if key.lower() == label.lower()),
                                   "Synthetic demo input: confirm this value and its evidence before use." if fill_other else match.group(0))
                text = text.replace(match.group(0), replacement, 1)
            if text != paragraph.text:
                paragraph.text = text
    for table_index, table in enumerate(document.tables):
        for row_index, row in enumerate(table.rows):
            for cell_index, cell in enumerate(row.cells):
                token = id(cell._tc)
                if token in seen:
                    continue
                seen.add(token)
                if table.rows and table.rows[0].cells[0].text.strip() == "Buyer ID" and row_index > 0 and cell_index == 2:
                    continue
                if PLACEHOLDER.search(cell.text):
                    value = cell.text
                    for match in PLACEHOLDER.finditer(cell.text):
                        label = match.group(1).strip()
                        replacement = next((item for key, item in INFO.items() if key.lower() == label.lower()),
                                           "Synthetic demo input: confirm this value and its evidence before use." if fill_other else match.group(0))
                        value = value.replace(match.group(0), replacement, 1)
                    cell.text = value

    if answers is SUPPORTED:
        document.add_page_break()
        document.add_heading("Appendix A — Synthetic checker evidence", level=1)
        disclaimer = document.add_paragraph()
        disclaimer.add_run("SYNTHETIC TEST DATA ONLY. ").bold = True
        disclaimer.add_run("These fictional records were created for exercising the local checker. They are not genuine bidder records and do not support any real procurement submission.")
        for title, body in (
            ("A1. Construction sequence", "Synthetic plan: equipment foundation set-out, civil works, cable route installation, earthing installation, inspections, equipment installation and staged tests. Outage boundaries require operator agreement."),
            ("A2. Acceptance register", "Synthetic records list: foundation inspection; earthing continuity and resistance test; protection relay test; commissioning checklist and operator sign-off. No actual test result is asserted."),
            ("A3. Fictional team and comparable work", "Fictional example person: Mira Example, proposed project manager. Fictional example reference: Demo Substation Alpha, 2022, 33 kV, 4 bays. Fictional record ID SYN-001; no real client or certificate is represented."),
        ):
            document.add_heading(title, level=2)
            document.add_paragraph(body)
    disclaimer = document.add_paragraph()
    disclaimer.add_run("SYNTHETIC TEST DRAFT — NOT A REAL BID OR PROCUREMENT DOCUMENT").bold = True
    disclaimer.style = "Caption"
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


template = library_document(PROJECT_ID, "vendor-response")
examples = [
    {"id": "synthetic-supported", "project_id": PROJECT_ID, "label": "Synthetic · evidence referenced",
     "description": "Completed demo response with explicitly fictional appendix references; tests evidence-grounded answers.",
     "expected_behavior": "No unfilled matrix answers; cited fictional evidence is in the DOCX. It is not independently verified.",
     "answers": SUPPORTED, "fill_other": True},
    {"id": "synthetic-unsupported", "project_id": PROJECT_ID, "label": "Synthetic · unsupported claims",
     "description": "Completed demo response containing intentionally unsupported fictional credentials and experience claims.",
     "expected_behavior": "Tests whether the model flags unsupported credentials/experience. All bidder claims are invented test data.",
     "answers": UNSUPPORTED, "fill_other": True},
    {"id": "synthetic-incomplete", "project_id": PROJECT_ID, "label": "Synthetic · partly blank",
     "description": "A response with two answered requirements and two intentionally blank rows.",
     "expected_behavior": "Tests missing-answer detection and verifies the model still checks answered rows.",
     "answers": {"DEMO-01": SUPPORTED["DEMO-01"], "DEMO-02": SUPPORTED["DEMO-02"]}, "fill_other": False},
]
manifest = []
for entry in examples:
    content = replace_placeholders(template.content, entry["answers"], entry["fill_other"])
    (OUT / f"{entry['id']}.docx").write_bytes(content)
    manifest.append({key: entry[key] for key in ("id", "project_id", "label", "description", "expected_behavior")})
(OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Generated {len(manifest)} synthetic review examples in {OUT}")
