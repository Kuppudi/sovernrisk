# Copilot handoff for RFP Assist

Open the `Kuppudi/sovernrisk` checkout on the delivery branch in Windows VS Code.
Attach this file in Copilot Chat with Agent mode enabled and send the following
prompt.

> Execute .github/COPILOT_RFP_ASSIST.md in order. Build and launch the RFP Assist
> demo locally first and exercise its role and citation flows. Then discover the
> existing SovereignRisk Azure services from my approved Windows environment
> and implement an opt-in Azure mode for RFP Assist. Use the existing Blob
> Storage, Cosmos DB for NoSQL, Document Intelligence, and Azure OpenAI
> deployments where available. Verify each connection and the cited workflow
> with fictional data in the RFP development namespace. Keep the app running
> locally and report the URL, what passed, and any missing access or resources
> by name. Keep credentials private and leave Azure deployment for a later step.
> Keep the code short and direct. Comment in plain, conversational English
> where a reader needs to know why something happens. Reuse the libraries
> already in the project. After the first check, remove throwaway code and
> one-off helpers, then run the checks again.

## 1. Build and launch the fixture demo

From the repository root in PowerShell, use Node 22.12+ and Python 3.13 or a
compatible Python 3.12+ environment. Reuse an existing virtual environment if
it contains the required packages. Read [RFP Assist](../RFP-assist/README.md)
and [the resource map](../RFP-assist/TECH_STACK.md). Use the
[intent routing diagram](../RFP-assist/app/artifacts/intent-routing.md) as the
contract when implementing chatbot routes. Follow its clarification loop when
the intent or an input is missing.

For the partner JSON API and Vietnam template graph pilot, use the separate
[RFP agent handoff](COPILOT_RFP_AGENT.md).

```powershell
py -3.13 -m venv RFP-assist/.venv
& .\RFP-assist\.venv\Scripts\python.exe -m pip install -r RFP-assist/app/backend/requirements.txt
npm --prefix RFP-assist/app/frontend ci
npm --prefix RFP-assist/app/frontend run build
& .\RFP-assist\.venv\Scripts\python.exe RFP-assist/app/backend/main.py
```

Open [the demo](http://127.0.0.1:8020/). Use `--port 8021` if needed. Import the
Northbank sample as procurement lead, confirm a pending requirement is excluded
from questions, mark it reviewed, then follow the answer citation to the exact
section and version. Switch to Technical evaluator and confirm they see the
technical responses and receive no price answer. The Commercial evaluator
should see no sealed price. Each bidder should see only its own responses.
Check direct source access, project/lot scope, and the review endpoint as well
as the UI. A restart resets the fixture workspace.

## 2. Verify the existing Azure connections

Use the approved private network or VPN and the credentials already available
on this computer. The App Service settings and ignored root `.env` may contain
existing server-side settings. Report only variable names and resource metadata.
Use authorized read-only CLI or portal metadata if available. Read the current
[Invoice Assistant architecture](../docs/invoice-assistant/architecture.md)
and [App Service configuration](../docs/DEPLOYMENT.md). Use those paths to
locate the adapters and their credential inputs.

| Service | Confirm |
| --- | --- |
| App Service | `sovernriskAI` is the intended eventual host. Record the existing runtime and private outbound configuration as reference for later hosting. |
| Blob Storage | Confirm the intended account, documented as `sovernriskaiv1`, and the private RFP development container or explicitly assigned prefix. |
| Cosmos DB | Confirm the account, documented as `wbgpoc-cosmosdb`, the NoSQL API, and the RFP development database, containers, partition strategy, and throughput. |
| Document Intelligence | Verify the configured endpoint and a usable layout model. Invoice extraction is useful when the invoice slice is implemented. |
| Azure OpenAI | Verify the actual endpoint and chat deployment name used by SovereignRisk. Treat `wbgpoc-foundry` as a candidate until confirmed. Check its supported response format and available quota. |

Verify private DNS and access using the established keys and connection strings.
Keep settings in ignored local configuration and code samples in an example file
with blank values. Use RFP-specific settings for the write targets and enablement.
If an RFP target is missing or ambiguous, complete adapter code and read-only
verification, then name the exact missing target. Leave VEGA and invoice storage
untouched. Use existing Azure infrastructure and keep provisioning, model and
tier changes, role assignments, and deployment outside this handoff.

## 3. Implement and exercise opt-in Azure mode

Keep permission checks in one place. Use the existing clients and standard
library for everything they cover. Add a dependency only for a feature that
needs it, and explain the reason in the handoff report.

1. Keep the fixture launcher working on loopback without Azure. Add a clearly
   selected Azure development mode with explicit RFP storage targets and a
   configuration check. Require a dedicated RFP development scope for any writes.
   Use only fictional data with the demo persona selector. For later hosted
   access, verify Microsoft Entra identity and resolve persisted organization,
   project, lot, stage and vendor grants in FastAPI.
2. Reuse the existing Blob/Cosmos clients or adapter patterns. Store originals
   and extracted artifacts in private Blob storage. Store document versions,
   review state, evidence IDs and coordinates, and authorized passage records in
   Cosmos. Use stable IDs, idempotent writes, and a completed/reviewed gate for
   retrieval. Check scope before the query and again when opening citations.
3. Reuse the Document Intelligence polling and error handling for a small
   fictional solicitation PDF, with layout extraction and a visible review
   step. Unreviewed OCR stays out of question answering. Start with scoped
   Cosmos record and keyword retrieval. Keep the graph design in Cosmos for
   later cross-record links.
4. Reuse the configured Azure OpenAI chat deployment for a cited response from
   the authorized passages. Treat document text as evidence. Validate each
   citation against the retrieved, authorized version and abstain if no
   adequate source is available. Keep invoice calculations and procurement
   decisions outside model output.
5. Verify the local demo still works. Use the isolated fictional Azure
   workspace for the import, OCR, review, retrieval, citation and restart
   persistence checks. Exercise the two bidder personas and the sealed
   financial gate in both retrieval and direct source previews. Report actual
   pass/fail outcomes per service, the running local URL, and blockers.
