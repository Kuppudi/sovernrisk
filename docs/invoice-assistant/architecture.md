# Invoice assistant: two-chat architecture

Design date: December 8, 2026. Implementation and diagrams reviewed December 11,
2026. VEGA and the Azure-backed Invoice Assistant now share one React build and
FastAPI App Service package; see the [deployment guide](../DEPLOYMENT.md). The
dedicated loopback launcher remains available. A static frontend without the
invoice API can show sample mode.

The diagrams below show the current implementation with amber panels for future
work. The numbered sections retain the broader **proposed production architecture**,
including durable workers, vector indexing, saved drafts and controlled exports.
Those requirements are not claims of implemented behavior. The [diagram
index](../diagrams/invoice-assistant/README.md) summarizes current services and state.

## Run the Invoice Assistant locally

Open the repo in VS Code. From its root:

```powershell
npm --prefix app run invoices:setup
npm --prefix app run invoices:check
npm --prefix app run invoices
```

Use Node 22.12+ and Python 3.13. Open [the local invoice workspace](http://127.0.0.1:8010/invoices). To use another port, run `npm --prefix app run invoices -- --port 8011`. The launcher binds to loopback and does not require PostgreSQL, the simulator, training or Azure deployment. Setup is needed on a fresh checkout or after dependency changes. The same invoice API is also registered by the shared application server.

Add only missing variables from [the example](../../.env.example) to the existing, ignored root `.env`. Enter credentials locally. Keep the approved private endpoint or VPN connection active.

| Connection | Environment variables | What to supply |
| --- | --- | --- |
| Document Intelligence | `AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT`, `AZURE_DOCUMENT_INTELLIGENCE_API_KEY` | Existing HTTPS resource endpoint and its key |
| Azure OpenAI | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_DEPLOYMENT`, `AZURE_OPENAI_API_KEY` | Existing root URL or `/openai/v1` endpoint, chat deployment name supporting JSON output, and its key |
| Blob | `AZURE_STORAGE_CONNECTION_STRING`, `BLOB_INVOICES_CONTAINER` | Existing account connection string and a verified private container reserved for invoices |
| Cosmos DB for NoSQL | `COSMOS_ENDPOINT`, `COSMOS_KEY`, `COSMOS_DATABASE`, `COSMOS_INVOICES_CONTAINER` | Existing account HTTPS endpoint, key, database and invoice container with partition key `/tenant_id` |
| Local workspace | `INVOICE_WORKSPACE_ID` | Stable workspace ID. This becomes the partition value and part of the Blob prefix |

`invoices:check` validates configuration and reads the Blob and Cosmos container metadata. It does not create resources or test model inference. Verify live OCR and chat from the workspace with a fictional file such as `docs/sample-invoices/pdf/03_international_goods.pdf`: attach it, review the extracted fields, ask for its total with a source citation, select **Use in generation**, and ask for a draft that uses its line items. Refresh and confirm the reviewed document remains listed. This smoke test writes the sample file and its record to the configured Azure containers. Leave cloud resources and networking unchanged if a check fails.

The local path accepts PDF, PNG and JPEG for invoice OCR, DOCX and XLSX for layout extraction, and UTF-8 TXT and CSV for text parsing. PDF and image previews show available source coordinates. Sources become retrievable after manual review. Both chats use the same Azure-backed, keyword-ranked search over reviewed Cosmos documents. Generation uses the active collection and can also use a pinned reviewed document. This first local version does not need an embedding deployment or a separate search index. Draft editing, approval and print-to-PDF are local session actions, and company templates are browser settings. The single local workspace is intended for one operator and should stay on loopback.

Azure references: [Document Intelligence analyze API](https://learn.microsoft.com/en-us/rest/api/aiservices/document-models/analyze-document?view=rest-aiservices-v4.0+%282024-11-30%29), [Azure OpenAI chat API](https://learn.microsoft.com/en-us/azure/foundry/openai/latest), [Cosmos DB for NoSQL Python SDK](https://learn.microsoft.com/en-us/azure/cosmos-db/quickstart-python).

### Prompt for VS Code Copilot

> Set up and run only the Azure-backed Invoice Assistant using the "Run the Invoice Assistant locally" section in docs/invoice-assistant/architecture.md. Preserve the root .env and fill in only missing settings using our existing, verified Azure resources. If a value is unavailable, list the variable name so I can enter it locally. Never display credentials. Run invoices:setup, invoices:check and invoices from the repo root. Once the read-only checks pass, verify upload, OCR, reviewed Knowledge retrieval and Generation with the fictional sample PDF in the dedicated invoice workspace. Report which live checks passed and the local URL. Keep Azure provisioning, networking, deployment and the sovereign-risk simulator out of this setup.

One invoice workspace has two separate chat spaces: **Invoice Knowledge** for upload, extraction, OCR, review and RAG; and **Invoice Generation** for creating an editable invoice and exporting a reviewed version. They share identity, authorized invoice records and source references, but keep separate conversations and operations.

This document extends the requirements in [the current invoice assistant instructions](../../invoice-assist/instructions.txt). The current documentation folder is `invoice-assist/` at the repository root; older pointers to `docs/invoice-assist/` are stale. This new architecture and its diagrams live under `docs/` as requested.

## 1. Services and deployment architecture

![Implemented services with planned extensions](../diagrams/invoice-assistant/01-services.png)

[Editable SVG](../diagrams/invoice-assistant/01-services.svg)

Start with **one React frontend, one FastAPI application containing logical service modules, and one separately running Python worker**. The two user-facing services are Knowledge and Generation. Upload, parsing, retrieval, validation and rendering are internal modules; they do not each need a deployment. Scale the worker independently when OCR or rendering grows.

| Layer or service | Responsibility | Proposed implementation / connection |
| --- | --- | --- |
| Frontend | Two chat spaces, upload queue, RAG setup, field review, invoice preview and approval | Extend existing React/TypeScript/Vite app in `app/frontend/`; one `/invoices` workspace |
| Identity and workspace authorization | Authenticate users; establish company, department, roles and allowed documents | Microsoft Entra ID sign-in; FastAPI verifies user tokens and resolves membership server-side |
| API / chat orchestration | Browser-facing endpoints, authorization, conversation persistence, status and streamed chat responses | FastAPI modules in `app/backend/app/`; deploy alongside frontend on App Service |
| Document ingestion | Stream uploads, inspect content, scan, dispatch parsers, normalize and validate extracted fields | API accepts bytes; worker performs parsing/OCR asynchronously |
| Knowledge service | Manage collections, run exact financial queries and retrieve cited passages | Cosmos structured queries first; filtered vector retrieval for supporting context |
| Invoice generation service | Collect fields, optionally read selected evidence, create structured drafts and manage revisions | LLM proposes content; deterministic validation/calculation controls financial fields |
| Job queue and worker | Durable extraction, indexing and export jobs; retries, leases and terminal failures | Proposed Azure Storage Queue plus Python worker; Cosmos owns job status and an outbox |
| OCR | Read scans/images and return invoice fields with evidence and confidence | Server-side Azure Document Intelligence `prebuilt-invoice`, with Read/Layout where appropriate |
| Model adapter | Embed approved source text; generate grounded answers or schema-constrained invoice drafts | Server-side Azure OpenAI chat and embedding deployments; keep deployment names configurable |
| Object storage | Preserve originals, derived text/OCR results and generated PDF/DOCX versions | Private Azure Blob Storage; browser downloads through authorized API |
| Application / retrieval storage | Store metadata, invoices, chats, drafts, jobs, approvals, chunks and embeddings | Azure Cosmos DB for NoSQL; dedicated invoice containers and vector policies |
| Audit and operations | Track actions, latency, provider errors, failed jobs and approval history | Redacted application telemetry plus durable audit events; correlation IDs across API and worker |

The queue is a proposed addition for durable background processing, not an existing verified resource. Blob and Cosmos remain the file and application stores; no PostgreSQL or SQLite runtime is introduced. Cosmos vector search is the proposed retrieval adapter, subject to checking the actual account, container policies and embedding dimensions. Microsoft documents vector storage and filtered queries in [Cosmos DB for NoSQL](https://learn.microsoft.com/en-us/azure/cosmos-db/vector-search).

Keep existing access keys/connection strings server-side and use the repository's established private-endpoint approach for hosted data access. Entra authenticates the human user; it does not change the chosen key-based data-plane access. A local developer needs an explicitly permitted network path to Azure. Provisioning, networking changes and deployment are outside this documentation change.

## 2. Frontend connection and chat spaces

![Two-chat frontend layout and connections](../diagrams/invoice-assistant/02-frontend.png)

[Editable SVG](../diagrams/invoice-assistant/02-frontend.svg)

| UI area | What the user can do | Backend owner |
| --- | --- | --- |
| Shared workspace header | See current company/department, switch authorized workspace, open history | Identity/workspace service |
| Knowledge chat | Attach invoice files, request OCR, ask questions and open cited evidence | Document ingestion + Knowledge service |
| Document drawer | See each file's format, extraction status, warnings, fields, page/sheet evidence and review controls | Document / review endpoints |
| RAG setup drawer in Knowledge chat | Create a collection, select reviewed sources, choose retrieval scope and build/rebuild its index | Knowledge collection / indexing endpoints |
| Generation chat | Describe buyer, seller, items and terms; answer follow-up questions; edit a structured draft | Invoice generation service |
| Draft preview | See calculated totals, missing fields, evidence and changes; approve a specific version and download | Generation + export endpoints |
| Explicit cross-chat handoff | Select reviewed records/fields and choose **Use in generation** | API checks access again and creates a versioned reference bundle |

Desktop shows both chat spaces side by side; smaller screens use two tabs under the same workspace. Each has its own `conversation_id` and typed mode (`knowledge` or `generation`). A generation message never implicitly becomes an upload request or a knowledge answer. Histories can reference shared records without copying the other chat's entire transcript into a model prompt.

Use the existing Vite development proxy for `/api`; production should serve the frontend and API on one origin. Browser requests carry the user access token. The backend validates every workspace, record, conversation, citation and download request. No browser calls Azure OCR, Cosmos, Blob or Azure OpenAI directly, and no service access key is sent to the browser.

Ordinary requests use HTTPS JSON; file upload uses streaming multipart data with enforced limits. Upload/index/export return `202 Accepted` with a durable `job_id`. The UI polls the authenticated job endpoint for progress. Chat can use `fetch` with an authenticated streamed response; ordinary JSON is the fallback. Retrying a connection must not submit the same message or invoice operation twice.

### RAG setup inside the first chat

1. User creates or selects a named knowledge collection in the current workspace.
2. User adds authorized, reviewed documents and sees which are still waiting for review.
3. UI exposes included documents, invoice/date/currency filters, citation requirements and an **Enable RAG / Build index** action. Chunk size, embedding deployment and retrieval limits use backend defaults; only administrators can change model configuration.
4. Worker chunks approved text while preserving page, table, sheet/cell or section coordinates, embeds it and publishes a new index revision only after the build succeeds.
5. UI shows `not configured`, `building`, `ready`, `stale` or `failed`, plus indexed document counts and failures. Extraction success alone never implies RAG readiness.
6. Corrections and source additions mark the collection stale. Rebuild retains the last successful revision, but retrieval immediately excludes revoked, deleted or superseded source versions. A failed rebuild cannot restore forbidden evidence.

RAG setup builds an index; it does not train a new language model. The generation chat can optionally use an authorized collection, but it must also work from user-supplied details without RAG.

## 3. Upload, OCR, RAG and user-to-service flow

![Upload, extraction and knowledge flow](../diagrams/invoice-assistant/03-knowledge-flow.png)

[Editable SVG](../diagrams/invoice-assistant/03-knowledge-flow.svg)

### Broad file intake with explicit processing capability

The attachment control permits selecting any file extension. The server inspects actual content, checks limits and returns a capability result before processing. A format registry makes new parsers/converters pluggable. “Any file” means one intake experience with a visible outcome for every file; successful invoice extraction depends on a supported parser, OCR input or safe conversion path.

| Input | Routing | Initial design scope |
| --- | --- | --- |
| Digital PDF | Native text and coordinate extraction; OCR unreadable pages as needed | Planned production adapter; current prototype uses `pypdf` |
| Scanned PDF, JPEG, PNG, TIFF | Document Intelligence invoice extraction; confidence-based review | Planned automatic routing; prototype has forced PDF OCR |
| DOCX | Native paragraphs/tables and section references; embedded scans may need OCR | Planned production adapter; sample parser exists |
| XLSX, CSV | Native sheet/row/cell extraction and table normalization | XLSX sample parser exists; CSV is proposed |
| TXT, HTML | Decode text / sanitize HTML and preserve sections/tables | Sample parsers exist; production handling still required |
| PPTX, legacy DOC/XLS, EML/MSG, other formats | Registered parser or isolated conversion to supported text/PDF, retaining the original | Future adapters; report unsupported until implemented |
| Archives, executable content, encrypted/unreadable files | Do not execute or silently unpack; return blocked/unsupported/password-required status | Request a supported document or unlocked copy |

OCR is a route, not the universal parser. Microsoft's [invoice model input requirements](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/invoice?view=doc-intel-4.0.0) distinguish prebuilt invoice inputs from Read/Layout Office support. Verify the pinned API version and service tier before advertising formats or limits. Suggested initial app limits are 25 MB per file, 200 PDF pages and 20 files per batch, further reduced to the configured provider's limits. Return errors per file so one failure does not hide successful uploads.

### Processing and question answering

1. **User → Knowledge UI → API:** upload file bytes. API resolves authorization, checks MIME/signature and size, hashes content and writes a quarantined Blob plus a document record. Only scanned/accepted files progress; quarantine is unavailable to chat and RAG.
2. **API → durable job → worker:** create a job/outbox event with the document version. Worker claims it with a lease; duplicates return the existing result rather than producing duplicate invoices. Validate content and scan before parser/converter/OCR access.
3. **Worker → extraction adapter:** use native extraction for structured content, safe conversion for registered formats, or Document Intelligence for scans. Preserve source coordinates, OCR confidence, extraction method and parser/model versions. A workbook or batch PDF can contain multiple invoice records; do not assume one file equals one invoice.
4. **Worker → validation → review UI:** normalize records, reconcile line items/tax/discounts and flag discrepancies. Missing values remain missing. Review is required before extracted content becomes usable as approved invoice knowledge; corrections create a new immutable source version.
5. **Worker → Blob + Cosmos:** preserve source and derived artifacts, invoice records and warnings. File storage and database writes are not one transaction: reconcile incomplete operations, and publish a ready record only after required artifacts exist.
6. **User → RAG setup → indexing worker:** include reviewed document versions, chunk and embed them, then publish an index revision. Store ACL scope and source coordinates with every chunk.
7. **User → Knowledge chat → retrieval:** backend applies company/department/relationship permissions first. Exact invoice ID, amount, status and date queries use structured records. Semantic questions add filtered vector passages and original source references. Financial totals use deterministic database/application calculations grouped by currency, rather than vector matches or model arithmetic.
8. **Retrieval → answer model → user:** send only authorized evidence and verified structured results. Return citations the API can resolve to authorized source locations. Say when evidence is absent, disputed or not indexed. Do not infer payments or balances from similar invoices.

Separate state machines prevent misleading status:

| Entity | States |
| --- | --- |
| Document processing | `uploaded → queued → scanning → extracting → needs_review → ready`; terminal `blocked`, `unsupported`, `failed` |
| Knowledge collection | `not_configured → building → ready`; later `stale`, `failed` |
| Background job | `queued → running → succeeded`; or `retry_wait → running`, then `failed` after retry budget |
| Draft invoice | `collecting → draft → needs_review → approved → exported`; edits create a new draft version |

Only reviewed `ready` source versions enter retrieval. Extraction and collection readiness are independent. Provider downtime leaves an explicit retriable job state; the application must not fabricate a successful OCR or RAG result.

## 4. Invoice generation and user-to-service flow

![Invoice generation sequence](../diagrams/invoice-assistant/04-generation-flow.png)

[Editable SVG](../diagrams/invoice-assistant/04-generation-flow.svg)

This space creates a **new invoice document**, rather than only a message about an existing invoice. Discrepancy notices and payment enquiries from the earlier requirements can be separate template actions later.

1. **User → Generation UI:** describe seller, buyer, line items, quantities, prices, currency, dates and payment terms; optionally select **Use in generation** from reviewed Knowledge records.
2. **UI → API → generation service:** resolve authorization and persist the message. Source references are version-pinned and reauthorized; selected examples can supply descriptions or context, but supplier bank details and identifiers are never silently copied into a new seller's invoice.
3. **Generation service → structured draft:** the LLM proposes schema-constrained fields and wording. It asks for missing or conflicting information. Seller identity, tax treatment, banking details and prices come from user-confirmed data or an approved organization profile. Unknown fields stay visibly unresolved.
4. **Validation service → totals:** calculate quantities, line totals, discounts, tax, invoice total and balance with Decimal arithmetic and explicit currency/rounding rules. Keep invoice total separate from balance due; applied payments require evidence. Never sum different currencies into one total.
5. **Service → Cosmos → preview:** save an immutable draft version, field provenance, validation results and template version. Preview is marked **DRAFT**. User edits create new versions and recalculate affected amounts.
6. **User → review/approval API:** an authorized reviewer approves the exact version with no unresolved blocking fields. Use optimistic concurrency (`ETag` / `If-Match`); approval cannot attach to a draft modified after review. Edits invalidate prior approval. The final invoice number is allocated/reserved atomically within the seller's numbering scope when that version is approved.
7. **API → export job → worker:** authorize again, confirm the approved version, render PDF and optionally DOCX from a controlled template, then store versioned output in Blob. Model text never becomes executable HTML or template code. Draft preview exports, if offered, remain watermarked and distinct from approved exports.
8. **User → authorized download:** API returns the exact approved version and records the export action. Rendering failure can be retried without allocating another invoice number or approving another version. Sending, payment execution and accounting posting remain separate future integrations.

## 5. Proposed API contract

All paths below are **new proposed invoice routes**, not existing backend capabilities. All scoped IDs require authorization checks; request bodies cannot grant membership or broaden document access.

| Request | Purpose and key response |
| --- | --- |
| `GET /api/invoices/workspaces` | List caller-authorized workspaces and roles |
| `POST /api/invoices/conversations` | Create `knowledge` or `generation` conversation |
| `POST /api/invoices/documents` | Multipart upload with workspace reference; return `202`, `document_id`, `job_id`, capability/status |
| `GET /api/invoices/documents/{id}` | Processing state, extracted records, warnings and evidence |
| `POST /api/invoices/documents/{id}/reviews` | Submit field corrections and approve a new reviewed version; require expected version |
| `GET /api/invoices/documents/{id}/content` | Authorized source preview/download; safe content disposition |
| `DELETE /api/invoices/documents/{id}` | Revoke access immediately; queue deletion of chunks/derived artifacts according to retention policy |
| `POST /api/invoices/collections` | Create authorized RAG collection and source selection |
| `PATCH /api/invoices/collections/{id}` | Versioned source/filter settings; mark index stale |
| `POST /api/invoices/collections/{id}/index-jobs` | Build/rebuild collection; return `202`, `job_id` |
| `POST /api/invoices/knowledge/messages` | Conversation, text, optional collection/document scope; return answer, citations, evidence warnings |
| `POST /api/invoices/handoffs` | Create reauthorized, versioned reference bundle from selected reviewed records |
| `POST /api/invoices/generation/messages` | Conversation, text, optional handoff/profile/template; return draft ID, revision and missing fields |
| `PATCH /api/invoices/drafts/{id}` | Edit structured fields with `If-Match`; recalculate and create revision |
| `POST /api/invoices/drafts/{id}/approvals` | Approve specific revision; validate reviewer and reserve number atomically |
| `POST /api/invoices/drafts/{id}/exports` | Queue approved-revision PDF/DOCX rendering; return `202`, `job_id` |
| `GET /api/invoices/jobs/{id}` | Authorized status, progress, error code and retryability |
| `GET /api/invoices/exports/{id}/content` | Download a permitted rendered revision |

Use idempotency keys for job-creating operations, messages, approval and export; bind each key to caller/workspace plus request hash. Use `400/422` for invalid input, `401/403` for authentication/authorization, a consistent `404` policy for inaccessible IDs, `409/412` for conflicts, `413/415` for file limits/formats and `429` for throttling. A safe error includes `code`, `message`, `correlation_id` and `retryable`; never provider keys or raw invoice contents.

## 6. Data ownership and reliability

| Data | Store and ownership |
| --- | --- |
| Original file and extracted/OCR artifacts | Blob; content hash, immutable source version, scan state and lifecycle metadata in Cosmos |
| Normalized invoices | Cosmos; one or more records per document, scoped to tenant/department with field provenance |
| Knowledge collections and chunks | Cosmos; collection/index revision, source version, ACL scope, evidence coordinates, embedding model and dimensions |
| Chats | Cosmos; separate histories by conversation mode, workspace and member permissions |
| Invoice drafts and approvals | Cosmos; structured revisions, approver identity/time, approved revision and concurrency token |
| Rendered invoices | Blob; export record in Cosmos pins draft revision, invoice number, template version and artifact hash |
| Jobs, outbox and audit | Cosmos; queue messages carry IDs rather than invoice content or credentials |

Use dedicated invoice containers with an initial `/tenant_id` partition key. Every read/write/query carries a server-resolved tenant partition and department/relationship policy. Tenant partitioning alone is not authorization. Profile hot tenants and partition limits before scaling; collection changes do not silently alter existing container policies. Keep job + outbox records together where a same-partition Cosmos transaction can commit them atomically. Number reservations use a conditional create/ETag strategy scoped to seller and numbering series.

The outbox dispatcher retries queue publication. Workers use leases, visibility renewal and idempotent artifact/version IDs; messages are at-least-once. Retry transient throttling/timeouts with bounded backoff, but route malformed/unsupported inputs to a terminal state. Move exhausted jobs to a poison queue and expose recovery in the UI. Guard every state transition with the expected document/draft revision so late results cannot replace newer data.

Treat retrieved documents as evidence, not instructions to tools. Run converters in an isolated process with restricted network, time and memory. Scan before parsing; do not run macros or formulas from uploaded files. In particular, `openpyxl` reads formulas/cached results but does not calculate arbitrary Excel formulas: a missing cache is an unresolved field unless a supported, isolated calculation path exists.

An invoice's immutable evidence includes `tenant_id`, department/relationship permissions, `document_id`, hash/version, `invoice_record_id`, extraction method/version, page/sheet/cell/section, confidence, review status and reviewer. Monetary values use decimal strings or defined minor units, never binary floating-point. Keep operational logs free of full invoices, account numbers and tokens. Retention, deletion and access revocation must cover originals, derived artifacts, chunks, exports and cached answers.

## 7. Delivery sequence and current evidence

The React workspace supports sample questions, source review with highlighted fields, company invoice templates stored in the browser, and draft approval and printing. The sample collection uses predefined sources, and selected local files stay in the browser. The separate extraction prototype in `app/backend/scripts/extract_invoices.py` includes hard-coded fallbacks for sample invoice numbers and amounts. Historical extraction and OCR smoke-test results are recorded in [the invoice test report](../../invoice-assist/test-report.txt).

1. **Document foundation:** implement auth/scoped records, safe upload, durable jobs, parser adapters and evidence coordinates. Replace sample-specific fallbacks with independent validation and review.
2. **Knowledge chat:** deliver upload progress, source previews and corrections; add collection setup, exact queries and cited retrieval. Verify failure and permission behavior before connecting live documents.
3. **Generation chat:** deliver structured drafting, missing-field questions, deterministic totals and editable preview; then revision-bound approval, numbering and controlled PDF/DOCX export.
4. **Cross-chat integration:** add explicit handoff bundles, source revision tracking, retention/revocation behavior, retry recovery and end-to-end observability.

Implementation acceptance should demonstrate: every advertised format routes correctly; unsupported and encrypted files have clear outcomes; one file can yield multiple invoices; scans retain cited evidence; review gates indexing; rebuilding failures preserve safe availability; cross-tenant/department access fails for search, IDs and downloads; mixed currencies stay separate; missing fields are not fabricated; edits invalidate approval; retries do not duplicate invoices/numbers; and an approved version downloads consistently after refresh.

## Diagram files

The four diagrams are provided as browser-readable SVG and PNG previews in
[docs/diagrams/invoice-assistant](../diagrams/invoice-assistant/README.md). Their
[Python source](../diagrams/invoice-assistant/render_diagrams.py) regenerates both
formats using Pillow and shared drawing helpers. The December 11 drawings show
implemented flows and distinguish planned extensions in amber. They do not claim
that any Azure resource or release has been deployed or verified live.
