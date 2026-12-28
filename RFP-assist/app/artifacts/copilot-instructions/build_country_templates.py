"""Build the offline construction template library from its reviewed project catalog."""

import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from docx import Document
from docx.shared import RGBColor


HERE = Path(__file__).resolve().parent
DISCLAIMER = "DEMO TEMPLATE — NOT AN OFFICIAL WORLD BANK DOCUMENT"
SOURCE_CHECKED_ON = "2026-12-18"
VERSION = 1
ROLES = {"buyer-rfp": "Buyer RFP · Construction works", "vendor-response": "Vendor response · Construction works"}


def required(label):
    return f"[PROJECT INPUT REQUIRED: {label}]"


def load_projects():
    projects = json.loads((HERE / "country-template-projects.json").read_text(encoding="utf-8"))
    counts = Counter(row["country_code"] for row in projects)
    ids = {row["project_id"] for row in projects}
    if counts != {"VNM": 5, "IND": 5} or len(ids) != len(projects) or not all(re.fullmatch(r"P\d{6}", item) for item in ids):
        raise ValueError("Expected five distinct World Bank project IDs per pilot country.")
    return projects


def table(document, headers, rows):
    grid = document.add_table(rows=1, cols=len(headers))
    grid.style = "Light Shading Accent 1"
    for cell, text in zip(grid.rows[0].cells, headers, strict=True):
        cell.text = text
    for row in rows:
        for cell, text in zip(grid.add_row().cells, row, strict=True):
            cell.text = text


def buyer(document, row, requirements):
    document.add_heading("1. Procurement particulars", level=1)
    table(document, ("Field", "Buyer to complete"), [
        ("Buyer / implementing agency", required("legal name and authorized contact")),
        ("Package and location", required("solicitation reference, lot and work sites")),
        ("Procurement method", required("governing documents, method and applicable forms")),
        ("Timetable and submission", required("dates, time zone, channel and envelope rules")),
    ])
    document.add_heading("2. Scope and acceptance", level=1)
    document.add_paragraph(row["scope"])
    document.add_paragraph("Illustrative acceptance evidence: " + row["evidence"])
    document.add_paragraph(required("issued drawings, quantities, specifications and acceptance criteria"))
    document.add_heading("3. Response requirements", level=1)
    table(document, ("Demo ID", "Response requested"), requirements)
    document.add_paragraph("Replace demo IDs and instructions with the controlling solicitation and addenda before issue.")
    document.add_heading("4. Evaluation, pricing and contract", level=1)
    for label in (
        "approved qualification criteria, evidence rules and scoring if applicable",
        "pricing form, currency, quantities, taxes and commercial envelope rules",
        "completion milestones, payment certification, contract conditions and annexes",
    ):
        document.add_paragraph(required(label))


def vendor(document, row, requirements, buyer_id):
    document.add_heading("1. Vendor and submission details", level=1)
    document.add_paragraph(f"Paired demo buyer template: {buyer_id}. This does not identify an issued solicitation.")
    document.add_paragraph(required("legal bidder name, authorized signatory, solicitation version and addenda"))
    document.add_heading("2. Illustrative technical approach", level=1)
    document.add_paragraph(row["approach"])
    document.add_paragraph("Illustrative verification records: " + row["evidence"])
    document.add_paragraph(required("site-specific methodology, safety and environmental controls, resources and schedule"))
    document.add_heading("3. Requirements-response matrix", level=1)
    table(document, ("Buyer ID", "Requirement", "Response / exact evidence reference"), [
        (key, text, required("response and source document/version/page")) for key, text in requirements
    ])
    document.add_heading("4. Qualifications and commercial response", level=1)
    for label in (
        "verified credentials, comparable experience, staff availability and supporting evidence",
        "confirmed milestones, assumptions, exceptions and staffing commitments",
        "commercial form, currency, taxes and prices; separate if required by solicitation",
    ):
        document.add_paragraph(required(label))


def render(row, role, buyer_id, source_url):
    document = Document()
    properties = document.core_properties
    properties.title = f"{ROLES[role]} — {row['package']}"
    properties.author = "RFP Assist Demo"
    properties.created = properties.modified = datetime.fromisoformat(SOURCE_CHECKED_ON).replace(tzinfo=timezone.utc)
    header = document.sections[0].header.paragraphs[0]
    header.add_run(DISCLAIMER).bold = True
    header.runs[0].font.color.rgb = RGBColor.from_string("9C3520")
    document.sections[0].footer.paragraphs[0].text = f"RFP Assist demo | {row['country_code']} · {row['project_id']} | v{VERSION}"
    document.add_heading(properties.title, level=0)
    document.add_paragraph(DISCLAIMER).runs[0].bold = True
    document.add_paragraph(f"World Bank project reference: {row['title']} ({row['project_id']}, {row['country_code']}).")
    document.add_paragraph("The project is real. The package, requirements and approach in this document are illustrative; this is not a live procurement or a submission-ready document.")
    requirements = [
        ("DEMO-01", "Describe the proposed construction sequence and site constraints."),
        ("DEMO-02", "Explain how acceptance would be demonstrated: " + row["evidence"]),
        ("DEMO-03", "Identify relevant experience and personnel; attach traceable evidence."),
        ("DEMO-04", "Provide a programme, risk controls and exceptions for buyer review."),
    ]
    if role == "buyer-rfp":
        buyer(document, row, requirements)
    else:
        vendor(document, row, requirements, buyer_id)
    document.add_heading("Source and limits", level=1)
    document.add_paragraph(source_url)
    document.add_paragraph(f"World Bank Projects & Operations catalog checked {SOURCE_CHECKED_ON}; recorded project approval date {row['approval_date']}. The project reference does not establish a package scope, vendor credentials, deadline, or commercial terms.")
    original, stable = BytesIO(), BytesIO()
    document.save(original)
    # Normalize the ZIP timestamps so unchanged document versions keep their hashes.
    with ZipFile(original) as source, ZipFile(stable, "w") as target:
        for name in sorted(source.namelist()):
            target.writestr(ZipInfo(name), source.read(name), compress_type=ZIP_DEFLATED)
    return stable.getvalue()


def build(output):
    records, files = [], {}
    for row in load_projects():
        country, project_id = row["country_code"], row["project_id"]
        stem = f"{country.lower()}-{project_id.lower()}"
        buyer_id = f"{stem}-buyer-rfp"
        source_url = f"https://projects.worldbank.org/en/projects-operations/project-detail/{project_id}"
        for role in ROLES:
            template_id = f"{stem}-{role}"
            path = f"{country}/{template_id}/v{VERSION}/template.docx"
            content = render(row, role, buyer_id, source_url)
            files[path] = content
            records.append({
                "id": f"{template_id}:v{VERSION}", "template_id": template_id,
                "app": "rfp-assist", "record_type": "rfp-template", "schemaVersion": 1,
                "is_demo": True, "fictional_template": True, "version": VERSION,
                "country_code": country, "project_id": project_id, "role": role,
                "title": row["package"], "paired_buyer_id": buyer_id if role == "vendor-response" else None,
                "source": {"title": row["title"], "url": source_url, "checked_on": SOURCE_CHECKED_ON,
                           "approval_date": row["approval_date"]},
                "local_path": path, "proposed_blob_path": f"rfp-assist/templates/{path}",
                "content_sha256": hashlib.sha256(content).hexdigest(),
            })
    files["manifest.json"] = (json.dumps(records, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    for path, content in files.items():
        destination = output / path
        if destination.exists() and destination.read_bytes() != content:
            raise FileExistsError(f"Refusing to overwrite {destination}; use a fresh output directory or a new version.")
    for path, content in files.items():
        destination = output / path
        if not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as stream:
                stream.write(content)
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "country-templates")
    args = parser.parse_args()
    print(f"Built {len(build(args.output))} Word templates in {args.output}")