"""Read the local graph fixture and the versioned Word files it points to."""

import re
from pathlib import Path
from typing import Literal
from xml.etree import ElementTree
from zipfile import ZipFile

from pydantic import BaseModel, Field, TypeAdapter

Category = Literal["civil_works", "building_renovation", "electrical_works"]
SAMPLE_DIR = Path(__file__).resolve().parents[1] / "artifacts" / "sample-rfps"
WORD = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


class Template(BaseModel):
    country_code: str = Field(pattern=r"^[A-Z]{3}$")
    country_name: str
    category: Category
    template_id: str = Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")
    version: int = Field(ge=1)
    title: str
    file: str = Field(pattern=r"^[a-z][a-z0-9-]+\.docx$")
    fictional: bool = True

    @property
    def download_path(self) -> str:
        return f"/api/rfp/agent/templates/{self.template_id}/versions/{self.version}"


# Each row links a country and work category to one version of a sample template.
TEMPLATES = TypeAdapter(list[Template]).validate_json((SAMPLE_DIR / "template-graph.json").read_bytes())


def find_templates(country_code: str, category: str, template_id: str | None) -> list[Template]:
    # Use the latest fixture version per template. Other countries are never substitutes.
    matches: dict[str, Template] = {}
    for row in sorted(TEMPLATES, key=lambda item: item.version):
        if row.country_code == country_code and row.category == category and template_id in (None, row.template_id):
            matches[row.template_id] = row
    return list(matches.values())


def read_sections(template: Template) -> dict[str, list[str]]:
    with ZipFile(SAMPLE_DIR / template.file) as document:
        xml = ElementTree.fromstring(document.read("word/document.xml"))

    sections: dict[str, list[str]] = {}
    heading = ""
    for block in xml.findall("w:body/*", WORD):
        if block.tag.endswith("}p"):
            paragraph = "".join(node.text or "" for node in block.findall(".//w:t", WORD))
            if re.match(r"^[1-6]\. ", paragraph):
                heading = paragraph
                sections[heading] = []
            elif heading and paragraph:
                sections[heading].append(paragraph)
        elif heading and block.tag.endswith("}tbl"):
            for row in block.findall("w:tr", WORD):
                cells = [" ".join(cell.itertext()).strip() for cell in row.findall("w:tc", WORD)]
                sections[heading].append(" | ".join(value for value in cells if value))
    return sections
