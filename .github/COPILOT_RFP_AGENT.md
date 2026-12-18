# Copilot handoff for the Vietnam RFP agent demo

Attach this file, the
[captured Vietnam API walkthrough](../RFP-assist/app/artifacts/vietnam-rfp-api-walkthrough.json),
and the client’s graph schema in Copilot Agent mode. Paste the following prompt.

> Run the local RFP Assist REST demo, verify the five intent routes, and replay
> the captured Vietnam walkthrough with the conversation IDs returned at runtime.
> Then use the graph schema I provide to connect the read-only template lookup
> for Vietnam (VNM). Keep the JSON contract below. Verify template selection and
> draft creation, and show me the template ID, version, and source returned
> by the graph. Ask me about missing graph fields or approval rules. Keep
> the demo on loopback.

## Run the demo

In PowerShell at the repository root, reuse a Python environment with FastAPI
and Uvicorn or run these commands.

```powershell
py -3.13 -m venv RFP-assist/.venv
& .\RFP-assist\.venv\Scripts\python.exe -m pip install -r RFP-assist/app/backend/requirements.txt
& .\RFP-assist\.venv\Scripts\python.exe RFP-assist/app/backend/main.py
```

Open [local OpenAPI docs](http://127.0.0.1:8020/docs). The partner sends JSON
to `POST /api/rfp/agent/turn`. The launcher binds to loopback and the demo
uses fictional data without a sign-in flow.

## Request and response examples

The [captured walkthrough](../RFP-assist/app/artifacts/vietnam-rfp-api-walkthrough.json)
includes the full JSON for template lookup, draft creation, and clarification
that reroutes to a different intent. Use the port from the launcher when
replaying the requests. The capture ran on port 8022.

Send this to retrieve a reusable template reference.

```json
{
  "intent": "create_template",
  "message": "Return the reusable road works template for Vietnam.",
  "country_code": "VNM",
  "category": "civil_works"
}
```

Expect `status: "completed"` and `intent: "create_template"`. The local
fixture returns this `template` object alongside an editable outline.

```json
{
  "template_id": "northbank-civil",
  "version": 1,
  "country_code": "VNM",
  "category": "civil_works",
  "title": "Northbank Road and Drainage Works",
  "download_path": "/api/rfp/agent/templates/northbank-civil/versions/1",
  "fictional": true
}
```

Send this to fill a draft.

```json
{
  "intent": "draft_rfp",
  "message": "Prepare a project draft from this description.",
  "country_code": "VNM",
  "category": "civil_works",
  "project_name": "Lot 2 Access Road",
  "project_description": "Resurface the access road and replace three culverts.",
  "draft_sections": {
    "schedule": "Allow 100 calendar days from notice to proceed."
  }
}
```

Expect the matched template and an `artifact` with a draft ID, version,
editable sections, and `unresolved_sections`. The sample download opens
the source Word file. The filled draft is JSON, with any unknown fields
left open for review.

Use `intent` when the partner knows which action it wants. A prompt like
“Make me an RFP” returns `needs_clarification`, a question in `message`,
the missing field in `waiting_for`, and a `conversation_id`. Send the ID
with each reply. “A draft RFP” routes to `draft_rfp` and may lead to
another question. “A reusable road template for Vietnam” routes to
`create_template`. The local conversation store clears on restart.

The [routing diagram](../RFP-assist/app/artifacts/intent-routing.md) lists
the five intents. `revision` updates a section of the current artifact and
returns the old and new text. `research_question` returns cited excerpts
when the selected sample supports an answer. `general_chat` handles
conversational requests.

## Connect the graph

1. Start with [the catalog lookup](../RFP-assist/app/backend/agent_catalog.py)
   and [the fictional mapping](../RFP-assist/app/artifacts/sample-rfps/template-graph.json).
   Read the supplied schema to find the path from country **VNM** and work
   category to an approved RFP template. Confirm how the graph represents
   applicability, approval, version, and the actual file reference.
2. Implement a read-only lookup with the supplied schema and existing data
   connection. Keep the offline fixture available. Filter by the requested
   country and work category before choosing a version. Return eligible
   template IDs so the agent can ask the caller to choose when several
   fit. Return `template_unavailable` if none fits. Preserve the boolean
   `fictional` field and set it to false for a verified non-fictional source.
3. Connect download and research to the exact template version returned
   by lookup. Verify that the approved document opens and mark its
   provenance. The screenshot describes `wb-sea-data` research tools.
   Connect them as evidence sources if the client supplies access.
4. Demonstrate a real **VNM** lookup, a draft based on that approved
   template, and a clarification that reroutes to another intent. Report
   the actual template ID, version, source, and any missing inputs. Rerun
   the sample tests using the backend environment with `httpx` installed.

```powershell
$env:PYTHONPATH = "RFP-assist/app/backend"
& .\RFP-assist\.venv\Scripts\python.exe -m unittest discover -s RFP-assist/app/backend/tests -v
```
