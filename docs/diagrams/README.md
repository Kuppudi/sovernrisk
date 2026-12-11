# App architecture diagrams

Updated December 11, 2026 from the current source checkout, including its existing
local VEGA changes. These diagrams describe code paths and label planned
extensions. Resource names come from the documented inventory; they are not a
fresh Azure inventory or evidence of deployment.

| Diagram | PNG | Editable SVG |
| --- | --- | --- |
| Shared app, frontend routes, backend and deployment | [App overview](01-app-overview.png) | [SVG](01-app-overview.svg) |
| Features, service calls, storage and model providers | [Service connections](02-service-connections.png) | [SVG](02-service-connections.svg) |
| Data preparation, pressure score, K-means and forecast research | [ML workflow](03-ml-workflow.png) | [SVG](03-ml-workflow.svg) |
| VEGA, invoice and legacy report retrieval; planned vectors | [RAG flows](04-rag-flows.png) | [SVG](04-rag-flows.svg) |
| Named resources, configured dependencies and migration gaps | [Azure resource map](05-azure-resources.png) | [SVG](05-azure-resources.svg) |

The four [invoice detail diagrams](invoice-assistant/README.md) cover its services,
frontend state, Knowledge flow and Generation sequence.

## App overview

![Shared VEGA and Invoice Assistant app](01-app-overview.png)

## Service connections

![Features and the services they call](02-service-connections.png)

## ML workflow

![VEGA score, peer groups, export and separate model experiments](03-ml-workflow.png)

## Retrieval and grounded answers

![Implemented retrieval paths and planned vector extensions](04-rag-flows.png)

## Azure resources

![Documented Azure resources and implementation boundaries](05-azure-resources.png)

## Reading the diagrams

Blue, green and purple identify implemented code paths by role; they do not mean
a service is running in Azure. Amber marks planned work or a resource connection
that needs verification. Solid arrows show request/data flow; dashed arrows show
a proposed flow or a sequence lifeline.

- One Linux Python App Service serves VEGA and Invoice Assistant. Pushes build
  artifacts; deployment is a manual workflow action.
- VEGA reads the notebook export at `app/frontend/public/vega/risk.json`. The
  current export has 149 country profiles and 142 complete scores. Its equal-weight
  relative pressure score is separate from learned K-means groups and experimental
  Ridge forecasts. The main debt chart uses the published World Bank outlook.
- VEGA chat uses saved figures plus keyword-ranked bundled/local excerpts.
  Invoice chats use reviewed, workspace-scoped Cosmos documents with keyword
  ranking and an invoice-number boost. The older SQL report path uses BM25.
  None of these paths consumes an embedding deployment or vector index.
- Invoice originals and extraction/review records persist in Blob and Cosmos.
  Chats, collection selection, drafts and approvals remain in React session
  state; company templates use browser storage. PDF output uses browser printing.
- The selected storage target is Blob/ADLS plus Cosmos. Legacy SQL-backed report,
  observation and health endpoints are still a migration boundary. The diagrams
  do not imply PostgreSQL has been removed or should be restarted.
- Blob/Cosmos account names are candidates until matched to runtime settings.
  No Document Intelligence or OpenAI account name is inferred. The listed
  `wbgpoc-foundry` resource is not assumed to own either endpoint.

## Source evidence

| Area | Owning sources |
| --- | --- |
| Shared app | [React routes](../../app/frontend/src/main.tsx), [FastAPI server](../../app/backend/app/main.py), [deployment guide](../DEPLOYMENT.md), [package builder](../../app/backend/scripts/package_app_service.py) |
| VEGA ML and chart | [assessment notebook](../../app/vega/notebooks/wbg_risk_assessment.ipynb), [export](../../app/frontend/public/vega/risk.json), [debt chart](../../app/frontend/src/components/CountryDebtPanel.tsx), [VEGA guide](../../app/vega/README.md) |
| VEGA retrieval | [country chat route](../../app/backend/app/api/vega_chat.py), [bundled evidence](../../app/backend/app/services/vega_evidence.json) |
| Invoice adapters and retrieval | [Azure adapters](../../app/backend/app/services/invoice_azure.py), [invoice API](../../app/backend/app/api/invoices.py), [format routing](../../app/backend/app/services/invoice_documents.py) |
| Invoice state | [workspace UI](../../app/frontend/src/pages/InvoiceAssistant.tsx), [API client](../../app/frontend/src/features/invoices/azure.ts), [draft/template helpers](../../app/frontend/src/features/invoices/demo.ts) |
| Legacy reports and ML | [report processing](../../app/backend/app/services/debt_reports.py), [BM25/generation](../../app/backend/app/services/report_rag.py), [model card](../MODEL_CARD.md), [Azure ML job](../../.github/azure/default_training_job.yml) |
| Resources | [historical Azure inventory](../../.github/AZURE_SERVICES.md), [current deployment settings](../DEPLOYMENT.md), [migration runbook](../../.github/COPILOT_BLOB_COSMOS_MIGRATION.md) |

The inventory includes older implementation statements. Current adapter claims
are grounded in the source files above. Resource state, datastore bindings,
telemetry, authentication and private network reachability need live verification.
No Azure calls or deployment are part of this diagram update.

## Regenerate

With Python, Pillow, and Arial (macOS/Windows) or DejaVu Sans (Linux):

```sh
python3 docs/diagrams/render_diagrams.py
```

This regenerates all nine diagrams. To render only the invoice set:

```sh
python3 docs/diagrams/invoice-assistant/render_diagrams.py
```

[App renderer](render_diagrams.py), [invoice renderer](invoice-assistant/render_diagrams.py)
and [shared drawing code](drawing.py) define labels and geometry. The renderer
checks text bounds, includes accessible SVG titles/descriptions, and emits PNGs
at twice their logical dimensions.

Earlier `sovereignrisk-resource-map-2026-11-*.png` files and prompts are preserved
as historical snapshots. Use this index for the updated architecture.
