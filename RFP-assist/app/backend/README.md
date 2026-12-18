# Backend

Run `python RFP-assist/app/backend/main.py` from the repository root after
installing backend dependencies and building the frontend. The launcher binds
to loopback on port 8020. Open `/docs` on that origin for the API contract.

`schemas.py` defines procurement records and public response contracts.
`workspace.py` loads the fictional package, applies lot and envelope scope,
and serves reviewed evidence. The demo identity header selects a fictional
persona. Hosted service requires verified Entra identity and server-side
membership in place of this header.

The partner agent demo accepts JSON at `POST /api/rfp/agent/turn`. It runs
from the same local launcher and uses the fictional Word sample catalog.
See the [Vietnam agent handoff](../../../.github/COPILOT_RFP_AGENT.md) for
requests, responses, and the client graph connection steps.
