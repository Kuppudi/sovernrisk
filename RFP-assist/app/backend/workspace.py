"""Fixture storage and access policy for the loopback-only demo."""

import re
from dataclasses import dataclass
from pathlib import Path
from threading import RLock

from fastapi import HTTPException

from schemas import (
    Answer,
    BidderResponse,
    Citation,
    Envelope,
    Persona,
    ReviewedRequirement,
    ReviewState,
    Sample,
    VisibleResponse,
    WorkspaceView,
)


@dataclass(frozen=True)
class Grant:
    persona: Persona
    lot_id: str
    review: bool = False
    envelope: Envelope | None = None
    vendor_id: str | None = None


def question_key(question: str) -> str:
    return " ".join(re.findall(r"\w+", question.casefold()))


class DemoWorkspace:
    def __init__(self):
        fixture = Path(__file__).resolve().parents[1] / "artifacts" / "fictional-works-package.json"
        self.sample = Sample.model_validate_json(fixture.read_text(encoding="utf-8"))
        lot = self.sample.lot.id
        grants = (
            Grant(Persona(id="procurement", label="Procurement lead"), lot, review=True),
            Grant(Persona(id="technical", label="Technical evaluator"), lot, envelope=Envelope.technical),
            Grant(Persona(id="commercial", label="Commercial evaluator"), lot, envelope=Envelope.financial),
            Grant(Persona(id="granite", label="Bidder · Granite Civil"), lot, vendor_id="granite"),
            Grant(Persona(id="shoreline", label="Bidder · Shoreline Works"), lot, vendor_id="shoreline"),
        )
        self.grants = {grant.persona.id: grant for grant in grants}
        self.path = (f"/api/rfp/projects/{self.sample.project.id}"
                     f"/procurements/{self.sample.procurement.id}/lots/{lot}")
        self.imported = False
        self.reviewed: set[str] = set()
        self.lock = RLock()

    def authorize(self, identity: str | None, scope: tuple[str, str, str]) -> Grant:
        grant = self.grants.get(identity or "")
        if grant is None:
            raise HTTPException(401, "Select a demo persona.")
        if scope != (self.sample.project.id, self.sample.procurement.id, grant.lot_id):
            raise HTTPException(404, "Workspace unavailable.")
        return grant

    def may_read_bid(self, grant: Grant, bid: BidderResponse) -> bool:
        if grant.lot_id != bid.lot_id:
            return False
        if grant.vendor_id:
            return grant.vendor_id == bid.vendor_id
        if grant.envelope != bid.envelope:
            return False
        procurement = self.sample.procurement
        if bid.envelope == Envelope.technical:
            return procurement.technical_open
        return procurement.financial_open

    def visible_bids(self, grant: Grant) -> tuple[BidderResponse, ...]:
        return tuple(bid for bid in self.sample.bids if self.may_read_bid(grant, bid))

    def answer_sources(self, grant: Grant):
        if self.imported:
            for item in self.sample.requirements:
                if item.id in self.reviewed:
                    yield item.citation, item.questions
        for bid in self.visible_bids(grant):
            yield bid.citation, bid.questions

    def view(self, grant: Grant) -> WorkspaceView:
        with self.lock:
            requirements = ()
            if self.imported:
                requirements = tuple(
                    ReviewedRequirement(
                        id=row.id, title=row.title, category=row.category, citation=row.citation,
                        status=ReviewState.reviewed if row.id in self.reviewed else ReviewState.pending,
                    )
                    for row in self.sample.requirements
                    if grant.review or row.id in self.reviewed
                )
            return WorkspaceView(
                persona=grant.persona,
                project=self.sample.project,
                procurement_reference=self.sample.procurement.reference,
                stage=self.sample.procurement.stage,
                lot=self.sample.lot,
                source_title=self.sample.source_title,
                imported=self.imported,
                can_review=grant.review,
                requirements=requirements,
                responses=tuple(
                    VisibleResponse(
                        id=bid.id, vendor=bid.vendor, envelope=bid.envelope, citation=bid.citation,
                        requirement_ids=tuple(rid for rid in bid.requirement_ids if rid in self.reviewed),
                    )
                    for bid in self.visible_bids(grant)
                ),
                suggested_questions=tuple(questions[0] for _, questions in self.answer_sources(grant) if questions),
            )

    def import_sample(self, grant: Grant) -> WorkspaceView:
        if not grant.review:
            raise HTTPException(403, "Only the procurement lead can import the sample.")
        with self.lock:
            self.imported = True
            return self.view(grant)

    def review(self, grant: Grant, requirement_id: str) -> WorkspaceView:
        if not grant.review:
            raise HTTPException(403, "Only the procurement lead can review a requirement.")
        with self.lock:
            if not self.imported or not any(row.id == requirement_id for row in self.sample.requirements):
                raise HTTPException(404, "Requirement unavailable.")
            self.reviewed.add(requirement_id)
            return self.view(grant)

    def source(self, grant: Grant, citation_id: str) -> Citation:
        with self.lock:
            if grant.review and self.imported:
                for item in self.sample.requirements:
                    if item.citation.id == citation_id:
                        return item.citation
            for citation, _ in self.answer_sources(grant):
                if citation.id == citation_id:
                    return citation
        raise HTTPException(404, "Source unavailable.")

    def answer(self, grant: Grant, question: str) -> Answer:
        key = question_key(question)
        with self.lock:
            matches = [
                citation for citation, questions in self.answer_sources(grant)
                if any(key == question_key(prompt) for prompt in questions)
            ]
        if len(matches) == 1:
            return Answer(text=matches[0].excerpt, citation=matches[0])
        return Answer(text="I don’t have a matching source available for this question. Try a suggested question.")
