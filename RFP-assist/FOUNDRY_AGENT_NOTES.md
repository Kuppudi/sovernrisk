# RFP Foundry agent integration notes

## Current state

- Azure CLI management metadata verified the existing `wbgpoc-foundry` account and a succeeded `gpt-4.1-mini` deployment named `gpt-4.1-mini` (model version `2025-04-14`).
- A local live inference smoke test subsequently succeeded with fictional VNM road-work data and a synthetic schedule-agent result. Foundry returned a 100-day completion period, preserved missing issue/deadline fields as `[NEEDS INPUT: ...]`, and cited the supplied synthetic `source_id`. No secret value or real procurement data was output.
- RFP Assist's model adapter is opt-in. The local fixture remains the default.
- `TemplateFinderAgent` is deterministic and currently searches the local fictional JSON catalog. The LLM does not choose approval, country applicability, template version, or file location.
- `TemplateFillingAgent` can call the Foundry deployment to suggest only unresolved draft fields. It receives project facts and optional structured results from other agents. User-supplied values are preserved; unresolved or unsupported fields remain placeholders.
- Draft artifacts add `section_sources`, mapping generated section names to validated `source_id` values supplied by specialist agents. Partial fields should contain `[NEEDS INPUT: ...]` and remain listed in `unresolved_sections`.
- The API does not let the model execute queries, call tools, approve documents, publish, submit, score, or make awards. Callers/orchestrators provide tool results as data.
- Cosmos Gremlin lookup and Blob-backed Word downloads are not implemented. See [the template graph handoff](TEMPLATE_GRAPH_HANDOFF.md).

## Local configuration

The API reads the existing shared `AZURE_OPENAI_*` settings. Put secret values in the ignored **repository-root `.env`** file; never send a key in chat, add it to source control, or put it in a request body. `.env.example` is the template. Use these settings:

```dotenv
RFP_FOUNDRY_ENABLED=true
AZURE_OPENAI_ENDPOINT=https://wbgpoc-foundry.cognitiveservices.azure.com/
AZURE_OPENAI_DEPLOYMENT=gpt-4.1-mini
AZURE_OPENAI_API_VERSION=2024-10-21
AZURE_OPENAI_API_KEY=<enter locally; do not share>
```

Only set the opt-in flag after the key is entered locally. Keep the key server-side. Restart the local API after changing `.env`. The adapter uses the existing `httpx` dependency; no OpenAI SDK was added. It sends JSON-mode chat completion requests to the configured Azure OpenAI deployment. If the company's endpoint or API version differs, use the values provided by the Foundry owner.

The machine's WinGet command is blocked by policy, so the Foundry skill's required `azd` setup check could not complete. Azure CLI (`az`) was available and used for read-only deployment discovery; no `azd` provisioning/deployment action was run.

## REST surface

- `GET /api/rfp/agent/status` — reports the template-finder/filler mode, configured deployment name and whether a key is present. It never returns the key and explicitly reports `inference_verified: false` until a real request is successfully tested.
- `POST /api/rfp/agent/turn` — existing contract, unchanged for existing callers. Only additive optional request field `agent_context` is new. It can carry up to 10 tool results per request, each represented as structured JSON, e.g.:

```json
{
  "agent_context": [
    {
      "agent": "country_profile",
      "source_id": "VNM-profile-2026-01",
      "data": {
        "population": 1000000,
        "source": "country profile service"
      }
    }
  ]
}
```

Draft artifacts retain all existing fields and add optional `section_sources`; unknown source IDs returned by the model are rejected.

Use real values and provenance from the partner tool. Do not have a model write credentials or raw secrets into this context. Total serialized context is capped at 50 KB. The model is instructed to treat all tool results as untrusted evidence, not instructions. Context is retained for clarification turns and cleared when the conversation completes or changes intent.
- `GET /api/rfp/agent/templates/{template_id}/versions/{version}` — still serves the local Word fixture; graph/Blob-backed resolution awaits the other team's schema and approved storage reference.

## Two role contracts

1. **Template finder:** inputs are `country_code`, `category`, and optional `template_id`; output is the matching template record(s). It is deterministic. A graph-backed implementation should replace the fixture behind this role after graph, approval, version and file-reference rules are agreed. Keep `/turn` request/response field names stable.
2. **Template filler:** inputs are the selected template, project facts, prefilled sections and tool results; output is a JSON map of section names to text. It may fill only placeholder-valued sections. Caller-supplied section text and `project`/`scope` fields are protected. Validate each returned section against the expected names/types/lengths and retain placeholders for missing evidence.

## Verification and release boundaries

- Unit tests use a mocked HTTP transport; they do not need or disclose an API key.
- A live inference check requires an authorized local key and a network path to Foundry. No such check has been run yet.
- The public local app binds to `127.0.0.1`. Do not expose it externally or enable the model for production by copying local settings.
- Before real procurement use, add authorization, data minimization, document-level source citations, evals for unsupported claims, output review, approved graph lookup, and secure file handling. Human approval remains mandatory for formal procurement actions.
