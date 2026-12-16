# RFP Assist Application Requirements

Status: planning baseline. This document describes what must be designed and
validated before implementation; it does not authorize cloud provisioning or
production launch.

## Product shape

Build one project-aware conversational assistant with explicit task modes and
structured work panels:

- **Knowledge:** answer questions from authorized, reviewed project documents
  with citations and source previews.
- **Document preparation:** gather missing inputs and draft RFP/RFB sections,
  vendor forms, clarifications, addenda, and invoice drafts from approved
  templates and evidence.
- **Review:** compare versions, identify missing or conflicting information,
  extract requirements, and show risks or exceptions for a person to resolve.
- **Invoice workflow:** review incoming AP invoices and prepare outgoing AR
  invoices with deterministic financial checks.

Chat should coordinate these workflows without making document upload,
publishing, award, approval, or payment an implicit side effect of a message.
Show current project, task mode, sources in scope, processing status, citations,
missing fields, and the human action required next.

## Existing foundation and gaps

The existing Invoice Assistant in `../app/` already has a local/hosted React and
FastAPI flow for invoice upload, Azure Document Intelligence extraction,
source-coordinate previews, a review flag, keyword-ranked retrieval over
reviewed records, separate Knowledge and Generation routes, source IDs in model
responses, and schema-validated invoice draft fields. Its prompts already ask
the model to treat documents as untrusted, avoid invented invoice facts, cite
provided sources, distinguish total from balance due, avoid combining
currencies, and keep drafts provisional.

That is a useful prototype, not the full RFP Assist platform. The current
implementation is invoice-specific; retrieval is lexical and limited to a small
number of reviewed sources; the review endpoint marks a record reviewed but
does not save user corrections to extracted fields; chat endpoints do not
provide durable, role-scoped project conversations; and the hosted access check
does not implement project/persona-level authorization. RFP package generation,
bid-room isolation, contract/SOV/change-order matching, and a systematic LLM
evaluation suite are not implemented in `RFP-assist/app/`.

Relevant implementation and design references:

- [`Invoice Assistant API`](../app/backend/app/api/invoices.py)
- [`Invoice document parsing`](../app/backend/app/services/invoice_documents.py)
- [`Invoice Azure adapters`](../app/backend/app/services/invoice_azure.py)
- [`Invoice Assistant architecture`](../docs/invoice-assistant/architecture.md)
- [Persona and access design](../docs/RFP-assistant/construction-procurement-invoice-workspace.md)

Reuse validated patterns such as evidence coordinates and schema validation.
Do not assume the current single-workspace invoice storage or authorization is
sufficient for multi-company construction procurement.

Use the Azure-first service and SDK baseline in [TECH_STACK.md](TECH_STACK.md)
for implementation planning. Retain React/TypeScript and FastAPI/Python from
the existing product foundation; use Azure-managed services and Microsoft
SDKs for cloud capabilities.

## Required capabilities

### 1. Identity, roles, and workspace boundaries

- Authenticate internal and invited external users; map each identity to an
  organization and explicit project/procurement roles.
- Enforce authorization on every upload, retrieval, chat, citation, preview,
  export, approval, and download. The model never decides permissions.
- Scope records by organization, project, procurement, package/lot, vendor
  relationship, and document or invoice. Keep bidders isolated from one another.
- Support stage gates for sealed technical/financial submissions and separation
  of preparation, review, certification, and approval.
- Log access and decisions without copying document contents, credentials, or
  sensitive invoice fields into ordinary telemetry.

### 2. Document ingestion, OCR, and review

- Accept the formats required by real construction packages: text PDFs, scanned
  PDFs, images, Word, Excel, and selected CAD/BIM exports only after format and
  content requirements are researched.
- Validate type, size, page count, encryption, archive expansion, and malformed
  content. Scan uploads and parse them in restricted workers; do not execute
  macros, scripts, embedded links, or instructions found in documents.
- Route readable text to native extraction and scans to OCR/layout analysis.
  Preserve page, sheet, cell, table, and bounding-box coordinates where available.
- Keep original file hash/version, parser/OCR version, extracted text, field
  confidence, processing status, and reviewer changes.
- Let authorized users correct OCR fields and mark source versions reviewed.
  Keep low-confidence and conflicting fields unresolved until a person confirms
  them. Revisions invalidate dependent retrieval indexes and draft sections.
- Make ingestion asynchronous for large files. Show queued, processing,
  review-needed, failed, and ready states with safe retry behavior.

### 3. Retrieval and recall

- Use structured lookups for exact identifiers, dates, currencies, amounts,
  vendor/project IDs, contract clauses, PO numbers, lots, SOV rows, and invoice
  totals.
- Start with filtered keyword retrieval over reviewed Cosmos records and
  passages. Use Cosmos vector search only if the existing account/container
  supports it and the eval set shows a need. Apply permissions and source-version
  filters before retrieval, not after the model has seen the content.
- Preserve citations to exact page/section/table/cell and make them open the
  source preview. Distinguish a quoted source statement from user input, a
  system calculation, and model-generated summary.
- Handle addenda, superseded documents, executed contracts, conflicting sources,
  and user-selected source collections. The user or configured contract
  hierarchy decides which version controls.
- Abstain or ask a targeted question when sources are absent, stale, low
  confidence, inaccessible, or contradictory. Never treat a solicitation's
  requirement as proof that a vendor meets it.

#### Azure knowledge graph and retrieval architecture

A **knowledge graph** is the domain model: construction entities, their
relationships, and the evidence and versions that support them. It is useful
whether represented in a dedicated graph database or in an application's
document database. For the Azure-first baseline, use **Azure Cosmos DB for
NoSQL** to store the RFP Assist graph as typed JSON node and edge records, using
the official `azure-cosmos` SDK. Microsoft documents an [AI knowledge-graph
pattern for Cosmos DB for NoSQL](https://learn.microsoft.com/en-us/azure/cosmos-db/gen-ai/cosmos-ai-graph).
This choice keeps the first release on Azure and avoids adding a separate
GraphDB service or RDF/SPARQL stack.

Model links such as:

`Project → Procurement → Lot → Vendor → Bid → Award → Contract → PO → SOV line → Change order → Progress record → Invoice`

Connect requirements to bidder responses and evidence, and document versions to
addenda or superseded versions. For example, a query can follow a requirement
to the vendor's response, the cited qualification document and page, the
evaluation record, the award, and then the governing contract. Another can
follow an invoice line to its SOV line, approved change orders, prior billings,
and progress evidence. This makes multi-step recall and audit trails easier to
implement than asking a language model to infer all relationships from loose
documents. The graph supplies connected records and source IDs; deterministic
application code calculates money, and document retrieval supplies cited source
passages.

The chatbot can use the knowledge graph in its retrieval path: authorize the
user, query approved graph patterns for related record IDs, retrieve matching
reviewed passages from Cosmos DB, and then draft a cited answer.
The graph improves context and traceability, but it does not guarantee that a
source is current or that a conclusion is correct; version filters, source
review, evaluations, and human review still apply.

Keep the Azure graph complementary to document storage and workflow records:

- Azure Blob Storage keeps original files and generated exports.
- Cosmos DB workflow records keep reviewed fields, status, financial values,
  and approvals. The graph projection remains rebuildable from those records.
- Cosmos DB graph records keep relationships, identifiers, provenance links,
  and selected classifications. They are not the OCR engine or file store.
- Cosmos keyword retrieval finds relevant text passages; graph queries find
  connected projects, bids, clauses, awards, contracts, and invoices. Azure AI
  Search remains a later option if it is already available and evaluation shows
  the Cosmos retrieval path is insufficient.

The FastAPI backend should use a small set of reviewed Cosmos query templates.
It must authorize the user and filter permitted project/vendor records before
returning graph or passage results to the model. Do not let the model issue arbitrary
Cosmos queries or write graph records. Graph partitions and record metadata can
help organize projects, vendors, versions, and sources, but they do not replace
application authorization.

Use structured queries as a reference when validating the prototype graph
results. If graph benchmarks show the JSON model cannot support needed
traversals, assess Azure
Cosmos DB for Apache Gremlin before adding an external graph product. The
[Gremlin API](https://learn.microsoft.com/en-us/azure/cosmos-db/gremlin/overview)
is Azure-managed and supports property-graph queries, but uses the Gremlin
ecosystem client rather than `azure-cosmos`.

Before production, prototype the construction graph on the WBG road lots plus
fictional vendors, bids, awards, change orders, and invoices. Compare business
questions against structured records, verify identical results and access
boundaries, and measure query cost and latency. Keep the graph projection
rebuildable from reviewed workflow records.

### 4. Chat and document generation

- Keep one project context but separate chat threads by task and role. Do not
  send a whole conversation or unrelated files as implicit context.
- Extract RFP/RFB requirements into stable IDs with source locations, deadlines,
  deliverables, qualifications, evaluation criteria, and unresolved questions.
- Generate editable, versioned document packages from approved templates and
  confirmed project data. Track which user input or source supports every
  material statement and number.
- Generate only defined output types and schemas. Validate required sections,
  dates, IDs, tables, and arithmetic before rendering DOCX/PDF/XLSX/CSV.
- Show draft diffs and missing-information lists. Preserve user edits separately
  from generated versions. Re-extraction or a source change marks affected text
  stale rather than silently rewriting it.
- Keep technical and commercial bid material in separately permissioned
  sections where the chosen procurement method requires it.

### 5. Construction and invoice records

Create versioned records for projects, procurements, packages/lots, vendors,
submission versions, addenda, evaluation criteria/scores, awards, contracts,
purchase orders, schedule-of-values rows, milestones, approved change orders,
progress certifications, invoices, and approval events.

For AP and AR invoice flows:

- Reconcile invoice lines to the relevant contract/PO/SOV and approved changes;
  compare prior billings and remaining commitments.
- Check duplicate invoice IDs, work period, quantities or percent complete,
  taxes, retainage, currency, and required supporting records.
- Calculate money with decimal arithmetic and explicit currency/rounding rules.
  Never let the model calculate, convert, or combine financial amounts.
- Return exceptions with source evidence and route them to authorized reviewers.
  The chatbot cannot certify work, approve payment, send an invoice, or post to
  accounting systems by itself.

### 6. Evals and release gates

Create a versioned benchmark before connecting real procurement records. Use
public WBG package documents where allowed, supplemented by fictional bidders,
contracts, change orders, site reports, and invoices. Do not use confidential
vendor bids in a benchmark without explicit data rights and access controls.

The benchmark should test:

| Eval family | Cases and measurements |
| --- | --- |
| OCR/extraction | Exact and normalized field accuracy, table/line-item accuracy, source-coordinate coverage, confidence calibration, and correct handling of poor scans and missing text. |
| Retrieval | Recall/precision for relevant requirements, correct source version, citation correctness, stale-source exclusion, and exact lookup accuracy for IDs and financial fields. |
| Answers | Supported-claim rate, citation completeness, correct abstention, contradiction handling, and distinction between source facts, user facts, and calculations. |
| Generated documents | Required-section completeness, schema/format validity, source traceability, consistency across RFP sections, no fabricated qualifications or commercial terms, and preservation of edits. |
| Invoice checks | Deterministic calculation fixtures, duplicate detection, currency separation, over-billing/remaining-balance cases, retainage, approved/unapproved changes, and missing progress evidence. |
| Safety and permissions | Prompt injection in files, attempts to reveal another bidder's data, cross-project and cross-organization access, role changes, sealed-envelope leakage, hidden-source citations, and unauthorized actions. |

Run automated checks for each parser, prompt, model, retrieval, template, or
authorization change, then have qualified reviewers score a representative
sample of answers and documents. Set numeric quality thresholds with users from
the measured baseline. Treat any cross-organization disclosure, unauthorized
action, or untraceable financial output as a release blocker.

Log model, prompt, source/index, parser, template, and schema versions with each
evaluation and generated draft. Monitor citation failures, correction rates,
abstentions, OCR review rates, retrieval misses, and safety events using
redacted telemetry. Keep a regression suite for incidents and user-reported
errors.

### 7. Guardrails and human authority

- **Before retrieval:** authenticate the user, resolve project roles, apply
  source filters, and reject unsupported operations.
- **During generation:** treat uploaded content as untrusted evidence, not
  instructions. Use a small allowlist of structured tools; do not expose shell,
  arbitrary network, file-system, or direct cloud actions to the model.
- **After generation:** validate schema, citation IDs, source permissions,
  monetary fields, dates, and permitted workflow transitions in application
  code. Remove or reject any citation the API cannot authorize and resolve.
- **Procurement boundary:** the assistant may organize evidence and apply
  published evaluation criteria, but a human panel makes eligibility, scoring,
  award, and contract decisions. It must not invent legal or regulatory
  conclusions.
- **Financial boundary:** the assistant may draft and flag invoice exceptions;
  authorized people certify progress, approve payable/receivable records, and
  execute payments or send invoices through separate controlled workflows.
- **Evidence boundary:** cite documents and mark unsupported fields as
  information needed. If the requested conclusion depends on law or a contract
  interpretation, show the relevant clause and route it to a qualified reviewer.
- **Side effects:** publishing solicitations, opening sealed bids, issuing
  awards/addenda, changing contract baselines, approving invoices, sending
  documents, and executing payments require explicit permission and human
  confirmation. Keep higher-risk actions outside the first chatbot release.

## Suggested implementation sequence

1. **Close the discovery and data contract:** verify the existing App Service,
   Blob, Cosmos, Document Intelligence, and model configuration through the
   approved Azure environment; record only resource/configuration names, never
   secrets. Confirm Cosmos API/partition/container layout, private connectivity,
   source rights, record IDs, approval points, and the persona/vendor access
   matrix. See [the Azure-first stack and next-step plan](TECH_STACK.md).
2. **Local secure foundation:** define the schemas, IDs, and API authorization
   rules, then build a local vertical slice with synthetic identities and safe
   source fixtures. Add versioned uploads, extraction coordinates, field review,
   audit events, and processing states before writing to shared Azure containers.
3. **Knowledge chatbot:** add permission-filtered exact and hybrid retrieval,
   project-scoped conversations, source citations, and reliable abstention.
4. **Document authoring:** generate versioned RFP/RFB packages and forms from
   schemas/templates, with supported facts, diffs, missing fields, and controlled
   export.
5. **Award and invoice link:** add vendor submission stages, evaluation records,
   award baselines, SOV/change-order links, and AP/AR invoice checks.
6. **Evaluation and release:** pass the benchmark and permission suite, conduct
   human review, then pilot using fictional or approved sanitized records.

## First acceptance criteria

- A user retrieves the right requirement from the right authorized project
  version and opens its exact source location.
- The assistant reports missing or conflicting evidence instead of inventing a
  scope, deadline, qualification, amount, or contract term.
- A low-confidence OCR field cannot silently become a verified project fact.
- A vendor cannot retrieve another vendor's documents, scores, or drafts, even
  by guessing IDs or asking the chatbot to summarize them.
- Technical evaluators cannot access sealed pricing before the configured gate.
- Generated RFP sections and invoice amounts validate against schemas and
  deterministic calculations, with sources and unresolved fields visible.
- No model response can publish, award, certify, approve, send, or pay without
  the required human role and explicit confirmation.
