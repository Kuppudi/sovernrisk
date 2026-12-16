"""Data contracts for a procurement lot and its source evidence."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

RecordId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Project(Record):
    id: RecordId
    title: str


class Procurement(Record):
    id: RecordId
    project_id: RecordId
    reference: str
    stage: str
    technical_open: bool
    financial_open: bool


class Lot(Record):
    id: RecordId
    procurement_id: RecordId
    title: str


class Citation(Record):
    id: RecordId
    document_id: RecordId
    version: int = Field(ge=1)
    document: str
    section: str
    excerpt: str


class ReviewState(StrEnum):
    pending = "Pending review"
    reviewed = "Reviewed"


class Requirement(Record):
    id: RecordId
    title: str
    category: str
    citation: Citation
    questions: tuple[str, ...]


class ReviewedRequirement(Record):
    id: RecordId
    title: str
    category: str
    citation: Citation
    status: ReviewState


class Envelope(StrEnum):
    technical = "Technical"
    financial = "Financial"


class BidderResponse(Record):
    id: RecordId
    lot_id: RecordId
    vendor_id: RecordId
    vendor: str
    envelope: Envelope
    requirement_ids: tuple[RecordId, ...] = ()
    citation: Citation
    questions: tuple[str, ...] = ()


class VisibleResponse(Record):
    id: RecordId
    vendor: str
    envelope: Envelope
    requirement_ids: tuple[RecordId, ...]
    citation: Citation


class Sample(Record):
    project: Project
    procurement: Procurement
    lot: Lot
    source_title: str
    requirements: tuple[Requirement, ...]
    bids: tuple[BidderResponse, ...]


class Persona(Record):
    id: RecordId
    label: str


class Bootstrap(Record):
    path: str
    personas: tuple[Persona, ...]


class WorkspaceView(Record):
    persona: Persona
    project: Project
    procurement_reference: str
    stage: str
    lot: Lot
    source_title: str
    imported: bool
    can_review: bool
    requirements: tuple[ReviewedRequirement, ...]
    responses: tuple[VisibleResponse, ...]
    suggested_questions: tuple[str, ...]


class Question(Record):
    text: str = Field(min_length=1, max_length=400)


class Answer(Record):
    text: str
    citation: Citation | None = None
