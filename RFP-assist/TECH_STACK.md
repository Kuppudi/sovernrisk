# RFP Assist Azure-first technology baseline

The local fixture demo is implemented. The Azure inventory below comes from the
SovereignRisk repository and still needs to be verified in the target Azure
environment.

## Direction

Reuse the existing SovereignRisk Azure footprint and application patterns.
Keep the current React/Vite frontend and FastAPI backend in the existing Linux
App Service, use the existing Blob and Cosmos accounts, and reuse the current
invoice assistant's OCR/model adapters where the configured services are
available. Preserve the repository's key-based service access and private
network path. Do not switch authentication modes, increase service tiers, or add
Azure services as part of the planning step.

The product remains Azure-first without adding a second cloud, Neo4j, a separate
vector service, LangChain, or GraphDB to the first build. Use direct existing
service adapters and a small set of reviewed application tools. Azure AI Search,
Gremlin, Service Bus, and Functions are later options only if inventory and
measured requirements show they are needed and an existing resource is usable.

## Existing resource mapping

These names and states come from `docs/use-cases/azure-services-and-foundry-integration.md`,
`docs/AZURE_HANDOFF.md`, and the Invoice Assistant deployment notes. They are
repository-documented facts, not a live Azure inventory from this workspace.

| Existing resource | RFP Assist use | Verify before connecting |
| --- | --- | --- |
| Linux App Service `sovernriskAI` on plan `ASP-wbgpocrg-afce` | Serve the combined React frontend and FastAPI API on the existing origin. | Current deployment route, app settings, available runtime capacity, and outbound path to private endpoints. |
| Blob account `sovernriskaiv1` | Store RFPs, addenda, bidder submissions, evidence, and generated packages in a private, RFP-specific container or prefix. | Existing private container names, retention/version settings, allowed file size, and key-backed connectivity. |
| ADLS Gen2 account `sovernriskai` | Keep its existing data-lake role; it is not required for the first RFP document workflow. | Use only if a documented data-lake need arises. |
| Cosmos DB NoSQL account `wbgpoc-cosmosdb` | Store RFP workflow records and a separate rebuildable graph projection in an isolated database/container design. | Confirm API, databases, containers, partition keys, vector capability, throughput, and private endpoint access. Do not reuse VEGA or invoice containers. |
| PostgreSQL Flexible Server `sovernriskai-server` | Not selected for RFP Assist records; the current migration handoff selected no PostgreSQL runtime for that application path. | Preserve it for existing legacy routes that still depend on SQL. Do not change or disconnect those routes as part of RFP Assist. |
| Existing Document Intelligence integration | Extract text/layout and OCR from RFP and invoice documents through the existing invoice adapter. | Confirm the configured endpoint, supported model/format limits, and App Service connectivity. Do not create a second OCR resource. |
| Foundry resource `wbgpoc-foundry` | Candidate for grounded chat and document drafting if its existing model deployment is available. | Confirm endpoint, deployment name/version, access, quota, and network path. Repository notes say it is not yet an active application dependency. |
| Application Insights `sovernriskAI` | Reuse for operational telemetry if it is connected to the app. | Confirm current connection and ensure bid, invoice, and personal content is redacted. |
| Key Vault `wbgpocrgsovdiv6922738757` | Reuse only through the App Service's already configured secret references, if present. | Preserve the current secret-delivery setup; do not require new role assignments or migrate keys as part of this step. |
| Azure ML workspace `sovernriskAI-diviml` | No role in the first RFP Assist runtime. | Revisit only for a specific offline evaluation/training need. |

The repository documents existing access keys/connection strings and private
endpoints as the current data-service pattern. Use ignored local configuration
for local development and the existing server-side App Service settings when
hosted. Never print or commit secret values. Preserve existing Key Vault
references if configured; do not introduce managed-identity data access or new
RBAC assignments without a separate decision.

## Reuse-oriented stack

| Area | First choice | Libraries / Azure service | Role in RFP Assist |
| --- | --- | --- | --- |
| Frontend and API | Existing combined React/Vite + FastAPI deployment on `sovernriskAI` App Service | Existing `app/frontend` dependencies and Python backend packages | Keep same-origin routing. Add RFP UI/API routes to the existing release structure after local development; deployment remains manual. |
| Sign-in and roles | Existing App Service Authentication with Microsoft Entra ID | Existing App Service identity headers plus backend authorization records | Reuse the current sign-in gate. Add project, organization, vendor, procurement-stage, and sealed-envelope authorization in FastAPI; current shared-workspace sign-in alone is not sufficient. Confirm how invited vendors will authenticate before a real external pilot. |
| Service credentials | Existing API keys/connection strings, private endpoints, and App Service settings | Existing `httpx` adapters and Azure SDK clients; ignored `.env` for local work | Preserve current key-based connectivity and private routes. Use Key Vault references only if already configured. |
| Original and generated files | Existing Blob account `sovernriskaiv1` | Existing `azure-storage-blob` integration | Use a private RFP-specific container/prefix after its name and permissions are verified. Keep source hashes, versions, and access metadata in Cosmos. |
| OCR/layout extraction | Existing Document Intelligence resource used by Invoice Assistant | Reuse the current server-side `httpx` adapter and configuration first | Extract text/layout and OCR. Preserve source coordinates and confidence, and route uncertain fields to a reviewer. |
| Retrieval | Existing Cosmos DB for NoSQL patterns | Existing `azure-cosmos` client and current keyword/BM25-style retrieval pattern | Start with exact structured queries plus keyword passage retrieval. Consider vector settings already present in Cosmos only after inventory and evaluation. Azure AI Search is not a confirmed existing resource. |
| Language model | Existing Foundry/Azure OpenAI resource, if a usable deployment is confirmed | Reuse the current server-side `httpx` adapter and settings | Ground drafts and answers in authorized evidence, validate citations, and keep the model away from Azure credentials and unrestricted data tools. Do not create a model deployment during this planning stage. |
| Workflow records and knowledge graph | Existing Cosmos account `wbgpoc-cosmosdb` | Existing `azure-cosmos` package/client | Use isolated RFP records and a rebuildable JSON graph projection. Confirm database/container/partition design before any cloud write. |
| Async document work | Existing App Service and Blob/Cosmos infrastructure | Begin with local/background application workers; later evaluate Azure Storage Queue using the existing storage account if needed | Do not add Service Bus or Functions for the first slice. Keep long-running OCR out of the request path before real uploads are enabled. |
| Guardrails, evaluations, and telemetry | Application rules plus existing Application Insights | Existing FastAPI/Pydantic validation; current telemetry configuration | Begin with a local versioned eval corpus, deterministic invoice/procurement checks, citation checks, and access tests. No existing Azure AI Content Safety or Evaluation resource is confirmed. |
| Document authoring | Python file-generation libraries, running in the existing App Service | Add `python-docx` and `openpyxl` only when the local generation slice needs them | Generate from schemas and confirmed source data; validate output and store it in Blob. |

Reuse the existing backend's pinned dependency set wherever possible. Add a
package only when the local vertical slice needs it, then pin it in the project's
lock file. Do not add a new Azure resource or update service tiers to accommodate
a library choice.

## Azure knowledge-graph decision

Use the existing Azure Cosmos DB for NoSQL account for the initial construction
knowledge graph, after confirming its API and permitted database/container
layout.
Represent graph nodes and edges as typed JSON records with stable IDs,
project/vendor scope, source record IDs, version status, and provenance. Link
requirements to responses and evidence; link awards and contracts to payment
applications and invoice lines. The graph is a projection of reviewed records,
not the financial system of record and not a substitute for source documents.

This reuses the existing `azure-cosmos` integration and follows Microsoft's
documented AI knowledge-graph pattern for Cosmos DB for NoSQL. It is an
application-managed graph model rather than an RDF/SPARQL or Gremlin endpoint.
Native Gremlin is a later Azure option only if the measured query needs justify
it and the resource inventory confirms an approved existing capability.

Keep three retrieval jobs distinct:

- Cosmos keyword retrieval finds relevant text and exact source passages.
- Cosmos DB queries retrieve structured workflow records and connected graph
  entities.
- API code enforces tenant/project/vendor access, version precedence, money
  calculations, and permitted workflow transitions. Consider Azure AI Search
  later only if an available resource and eval results justify it.

The model receives only authorized results and cannot issue arbitrary SQL,
Cosmos queries, Gremlin traversals, or Azure actions.

## Security and boundary rules

- Authenticate people through the existing App Service Entra sign-in, then apply
  project/persona access rules in FastAPI. Reuse current server-side service
  credentials and private endpoints.
- Apply project, organization, vendor, procurement-stage, and sealed-envelope
  access rules in the API before querying passages or Cosmos DB.
- Carry access-scope metadata into passage and graph records, but do
  not treat those metadata fields as a replacement for API authorization.
- Keep the graph rebuildable from the reviewed Cosmos workflow records and
  preserve citations to source file versions.
- Use ordinary code with decimal arithmetic for invoice calculations and
  schema/rule checks for published procurement criteria.
- Require authorized human actions for publishing, bid opening, scoring,
  award, certification, invoice approval, and payment.

## Remaining planning requirements before Azure-connected development

1. **Live resource check:** the Azure CLI is not available in this workspace, so
   the inventory above could not be checked against the active subscription.
   From the approved Azure environment, confirm the current App Service settings,
   service endpoints, configured deployments, private DNS/routes, and which
   existing Blob/Cosmos containers the app may use. Record names and status only;
   keep credentials out of notes and chat.
2. **Cosmos contract:** confirm the NoSQL API, database and container boundaries,
   partition keys, throughput/vector settings, and data separation from VEGA and
   the Invoice Assistant. Define typed IDs and provenance for procurement,
   requirement, response, evidence, evaluation, award, contract, and invoice
   records before writing data.
3. **Authorization contract:** finalize which personas may read, submit, review,
   score, open commercial bids, approve invoices, and see other vendors' data.
   Existing App Service sign-in authenticates a user; FastAPI still needs to
   enforce these project/vendor/stage rules. Confirm how external vendors will
   sign in before a real vendor pilot.
4. **First-slice boundaries:** use the Georgia road RFB as a public research
   reference and fictional bidder submissions. Pin the formats in scope, source
   versioning, review states, and the first retrieval/generation acceptance
   cases. Keep public-source licensing restrictions in the research plan.
5. **Release thresholds:** set baseline targets for extraction accuracy,
   citation correctness, supported answers/abstention, and zero cross-vendor or
   sealed-price access leaks before connecting real vendor records.

These items can be closed as a short discovery/design checkpoint. Cloud writes
wait until the container layout, credentials path, and permission model are
confirmed.

## Local prototype and next development step

The React and FastAPI demo in `RFP-assist/app/` imports a fictional solicitation,
lets the procurement lead review individual requirements, and returns cited
excerpts. The API enforces lot, vendor, and envelope rules for the synthetic
personas. Demo review state lives in memory.

Next, verify the shared resources and implement an opt-in Azure development mode
for Blob, Cosmos, Document Intelligence, and Azure OpenAI. Follow the
[Copilot handoff](../.github/COPILOT_RFP_ASSIST.md) to build, connect, and
verify the workflow locally before later hosted integration.

## Official references for existing resources

- [Azure Blob Storage Python SDK](https://learn.microsoft.com/en-us/python/api/overview/azure/storage-blob-readme?view=azure-python)
- [Azure Cosmos DB Python quickstart](https://learn.microsoft.com/en-us/azure/cosmos-db/quickstart-python)
- [Azure Cosmos DB AI knowledge graphs](https://learn.microsoft.com/en-us/azure/cosmos-db/gen-ai/cosmos-ai-graph)
- [Azure Document Intelligence API](https://learn.microsoft.com/en-us/rest/api/aiservices/document-models/analyze-document?view=rest-aiservices-v4.0+%282024-11-30%29)
- [Azure OpenAI API](https://learn.microsoft.com/en-us/azure/foundry/openai/latest)
- [Azure Storage private endpoints](https://learn.microsoft.com/en-us/azure/storage/common/storage-private-endpoints)

## Future Azure options, not assumed to exist

- [Azure AI Search Python SDK](https://learn.microsoft.com/en-us/python/api/overview/azure/search-documents-readme?view=azure-python)
- [Azure Cosmos DB for Apache Gremlin](https://learn.microsoft.com/en-us/azure/cosmos-db/gremlin/overview)
- [Azure AI Content Safety Python SDK](https://learn.microsoft.com/en-us/python/api/overview/azure/ai-contentsafety-readme?view=azure-python)
- [Azure AI Evaluation Python SDK](https://learn.microsoft.com/en-us/python/api/overview/azure/ai-evaluation-readme?view=azure-python)
