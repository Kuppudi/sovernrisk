# RFP Response Assistant

Status: selected product direction on December 1, 2026; design only. No RFP
upload UI, agent orchestration, or response export is implemented by this document.

## Purpose and first version

Help a proposal author understand a Request for Proposal (RFP), investigate its
requirements against a selected reference library, and prepare an editable
response package in one workspace. This is the RFP assistant selected by the user,
not a project-review memo generator.

The first version accepts one text-readable RFP PDF and a small user-selected
library of reference documents. It supports general client RFPs; World Bank or
development-procurement documents can provide a domain-specific example. Reference
material must be supplied or explicitly selected. Public country reports can
support development context but cannot establish a supplier's experience,
certifications, staffing, prices, or ability to meet a requirement.

Use fictional, clearly labeled supplier material for a demonstration. Do not imply
that Cognizant capabilities or internal documents have been provided or verified.

## Three agents in one workspace

| Agent | Responsibility | Structured result |
| --- | --- | --- |
| PDF analyst | Read the RFP, summarize scope, and extract deliverables, requirements, deadlines, evaluation criteria, and ambiguities. | Summary and stable requirement IDs with document/page references and source text. |
| RAG research assistant | Answer user questions and retrieve evidence from the selected RFP and reference library. Identify missing or conflicting evidence and ask targeted clarification questions. | Answers, evidence references, and unresolved questions linked to requirement IDs. |
| Response writer | Draft the response using extracted requirements, retrieved evidence, and explicit user input. Request further research when a required section lacks evidence. | Editable proposal, requirements-response matrix, and clarification questionnaire. |

These are separate agent roles and tools, not three separately trained models.
Use a small explicit coordinator first. Parallel autonomous agents and a new
orchestration framework are unnecessary for the initial workflow.

## User workflow

1. Upload the RFP and select the reference documents for this workspace.
2. Inspect a cited summary, requirements, dates, and missing information.
3. Ask questions such as "Which requirements have supporting evidence?" or
   "What do we need to clarify before responding?"
4. Choose Generate response package. The writer requests missing evidence from
   the research assistant and requests missing RFP details from the PDF analyst.
5. Review and edit the draft beside its sources, then export the reviewed content.

Keep one conversation with an upload area, a requirements/source panel, and a
draft preview. Show which agent is working and provide a clear retry/error state.
Revised extraction or evidence selection must mark affected draft content stale
until regenerated; retain user edits separately from generated versions.

## Response templates

The proposal draft contains executive summary, understanding of requirements,
proposed approach, deliverables, implementation plan, assumptions, open questions,
and references. Include pricing, staffing, dates, or credentials only when supplied
with appropriate evidence or explicitly confirmed by the user; distinguish user
input from documentary evidence. Otherwise display an information-needed field.

The requirements-response matrix contains requirement ID, source page, requirement
text, draft response, supporting evidence, evidence status, and open question.
Use statuses Supported, Partially supported, Needs information, and Conflicting
evidence. These describe evidence coverage, not a certification of compliance.

The clarification questionnaire groups unresolved scope, technical, commercial,
and submission questions, with the relevant requirement IDs.

Initial exports should preserve these structures and citations in an editable
format such as Markdown and CSV. A polished Word/PDF export can follow after the
content and review workflow work. No proposal submission is part of the MVP.

## Shared evidence contract

Every source has a workspace ID, document ID, role (RFP, reference, or user input),
title, version/hash, and physical PDF page where applicable. Every extracted
requirement and generated section refers to stable source and requirement IDs.
Preserve verbatim source text alongside summaries so users can verify them.

Treat uploaded documents as untrusted content, never agent instructions. Restrict
retrieval to the current workspace and selected documents. An RFP requirement
states what a client wants; it is not evidence that the supplier can provide it.
Unknown figures, absent pages, conflicts, and extraction failures stay explicit.
Do not describe a cited passage as validated support merely because its ID exists.

## Implementation fit

Reuse the existing React/FastAPI application and the PDF page extraction,
retrieval, citation, and configurable Azure OpenAI patterns where suitable.
The current report retriever is country-scoped and SQL-backed; it is not already
an RFP workspace or an arbitrary user-upload service. Introduce workspace-scoped
schemas and storage deliberately rather than attaching private RFPs to the public
country corpus or expanding the official-report URL allowlist.

Follow the existing Blob/Cosmos direction for later durable storage, with
server-side keys and private endpoints. Actual connectivity and the storage
adapters still need implementation/verification. No new Azure resources, cloud
writes, hosted activation, or deployment are part of selecting this scope.

Keep sovereign prediction models and RFP language generation distinct. The RFP
assistant does not require a trained default-risk model or change its outputs.

## Delivery order and acceptance

1. PDF extraction and review: one readable PDF yields cited requirements and a
   summary. Reject oversized, malformed, encrypted, or textless inputs clearly;
   scanned-PDF OCR is a later extension. Verify against a manually annotated sample.
2. Evidence-backed chat: retrieve only selected workspace sources, retain page
   references, and return insufficient evidence when the reference library lacks
   support. Verify cross-workspace isolation and conflicting-source behavior.
3. Response package: generate all three outputs, keep requirement IDs consistent,
   identify unanswered requirements, and preserve user edits on export. Verify
   that unsupported credentials, prices, timelines, and compliance claims are not
   presented as established facts.
4. Agent handoff: demonstrate a writer request for missing evidence, a research
   response, and an unresolved user clarification appearing in the final draft.
   Unconfigured generation must report unavailable rather than simulate agents.

Out of the initial scope: automatic supplier scoring, contractual approval,
automatic bid submission, live enterprise connectors, custom model training,
multi-tenant production deployment, and replacement of the country dashboard.
