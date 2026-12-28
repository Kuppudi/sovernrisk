# RFP Assist: Construction Procurement and Invoices

## Use case

RFP Assist is a construction procurement workspace for owners and general
contractors. It is intended to help teams prepare and issue construction
solicitations, receive and evaluate vendor bids, record awards and contract
terms, and connect those terms to invoice workflows.

The workflow covers both sides of invoicing:

- **AP:** review incoming contractor and supplier invoices against the awarded
  contract, purchase order, schedule of values, approved change orders, and
  certified progress.
- **AR:** let a contractor prepare a progress invoice from its awarded terms and
  confirmed work, then route it for review and approval.

The visible actions depend on each person's organization and project role.
Vendors see their own released solicitation materials, submissions, awards,
contracts, and invoices. Internal evaluation and other vendors' information
remain restricted to authorized project users.

## First reference case

The research starting point is the World Bank-financed Georgia highway RFB for
the Trans-Caspian Transport Corridor project. Georgia's Roads Department is the
contracting authority; the World Bank and Asian Infrastructure Investment Bank
provide financing. The notice was marked Published with a January 18, 2027 bid
deadline when checked on December 16, 2026. The product is not a World Bank
product, and this project is a research reference rather than a reusable
solicitation form.

See the [persona and access research](../docs/RFP-assistant/construction-procurement-invoice-workspace.md)
for the role matrix, access boundaries, broader construction coverage, workflow,
and source links.

See [application requirements](REQUIREMENTS.md) for the chatbot, document
processing, retrieval, generation, evaluation, and guardrail plan.

The planned implementation is Azure-first. See [technology stack](TECH_STACK.md)
for the selected Azure services, integration SDKs, and knowledge-graph approach.

See [World Bank and Cognizant procurement research](RESEARCH.md) for the public
bidder-response, evaluation, award, supplier onboarding, and invoice workflows
used to ground the product.

## Run the local demo

Run from the repository root with Python 3.12+ and Node 22.12+.

```sh
python -m venv RFP-assist/.venv
RFP-assist/.venv/bin/python -m pip install -r RFP-assist/app/backend/requirements.txt
npm --prefix RFP-assist/app/frontend ci
npm --prefix RFP-assist/app/frontend run build
RFP-assist/.venv/bin/python RFP-assist/app/backend/main.py
```

Open [RFP Assist](http://127.0.0.1:8020/). As the procurement lead, import the
sample, open its cited section, mark a requirement reviewed, and ask the
corresponding suggested question. Switch personas to see which bid responses
each can read. The assistant matches supported questions to fixture excerpts.
Import and review state reset when the server restarts.

For Windows setup and wiring the shared Azure services, use the
[Copilot handoff](../.github/COPILOT_RFP_ASSIST.md).

The opt-in local Foundry drafting adapter and two-agent role boundaries are
documented in [Foundry agent notes](FOUNDRY_AGENT_NOTES.md). It uses the
repository-root `.env` and stays disabled unless `RFP_FOUNDRY_ENABLED=true`.

## Workspace layout

- `app/frontend/` — React and TypeScript workspace
- `app/backend/` — FastAPI demo, contracts, and access rules
- `app/personas/` — persona and role definitions for the product
- `app/artifacts/` — reusable product artifacts, sample forms, and fixtures

The demo covers solicitation requirements, role-scoped bid evidence, and cited
answers. Azure persistence, OCR, generated documents, scoring, awards, and the
invoice workflow are planned extensions. The existing Invoice Assistant in the
main `app/` tree is the integration reference.
