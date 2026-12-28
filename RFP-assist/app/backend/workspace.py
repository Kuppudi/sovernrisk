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
    Requirement,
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


QUESTION_WORDS = re.compile(r"\w+")


class DemoWorkspace:
    def __init__(self):
        fixture = Path(__file__).resolve().parents[1] / "artifacts" / "copilot-instructions" / "fictional-works-package.json"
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

    def visible_records(
        self, grant: Grant, *, include_pending: bool = False,
    ) -> tuple[list[Requirement], list[BidderResponse]]:
        # The workspace, answers, and source previews all use this same filter.
        requirements = [
            row for row in self.sample.requirements
            if self.imported and (row.id in self.reviewed or (include_pending and grant.review))
        ]
        procurement = self.sample.procurement
        open_envelopes = {
            Envelope.technical: procurement.technical_open,
            Envelope.financial: procurement.financial_open,
        }
        bids: list[BidderResponse] = []
        for bid in self.sample.bids:
            if bid.lot_id != grant.lot_id:
                continue
            if grant.vendor_id:
                # A bidder can still see their own sealed submission.
                if bid.vendor_id == grant.vendor_id:
                    bids.append(bid)
            elif bid.envelope == grant.envelope and open_envelopes[bid.envelope]:
                bids.append(bid)
        return requirements, bids

    def view(self, grant: Grant) -> WorkspaceView:
        with self.lock:
            requirements, bids = self.visible_records(grant, include_pending=True)
            return WorkspaceView(
                persona=grant.persona,
                project=self.sample.project,
                procurement_reference=self.sample.procurement.reference,
                stage=self.sample.procurement.stage,
                lot=self.sample.lot,
                source_title=self.sample.source_title,
                imported=self.imported,
                can_review=grant.review,
                requirements=tuple(
                    ReviewedRequirement(
                        id=row.id, title=row.title, category=row.category, citation=row.citation,
                        status=ReviewState.reviewed if row.id in self.reviewed else ReviewState.pending,
                    )
                    for row in requirements
                ),
                responses=tuple(
                    VisibleResponse(
                        id=bid.id, vendor=bid.vendor, envelope=bid.envelope, citation=bid.citation,
                        requirement_ids=tuple(rid for rid in bid.requirement_ids if rid in self.reviewed),
                    )
                    for bid in bids
                ),
                suggested_questions=tuple(
                    row.questions[0] for row in requirements if row.id in self.reviewed and row.questions
                ) + tuple(
                    bid.questions[0] for bid in bids if bid.questions
                ),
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
            requirements, bids = self.visible_records(grant, include_pending=True)
            for row in (*requirements, *bids):
                if row.citation.id == citation_id:
                    return row.citation
        raise HTTPException(404, "Source unavailable.")

    def answer(self, grant: Grant, question: str) -> Answer:
        # Match the sample questions even when capitalization or punctuation changes.
        words = QUESTION_WORDS.findall(question.casefold())
        with self.lock:
            requirements, bids = self.visible_records(grant)
            matches = [
                row.citation for row in (*requirements, *bids)
                if any(words == QUESTION_WORDS.findall(prompt.casefold()) for prompt in row.questions)
            ]
        if len(matches) == 1:
            return Answer(text=matches[0].excerpt, citation=matches[0])
        return Answer(text="I don’t have a matching source available for this question. Try a suggested question.")
