# RFP template graph handoff

**Audience:** the team preparing country-specific dummy RFP templates and loading their metadata into the existing Cosmos DB Gremlin graph.

**Purpose:** provide a read-only template lookup for RFP Assist, initially testable with Vietnam (VNM), without changing the existing REST request/response contract. This is a proposed integration contract for dummy data; it is not confirmation that the graph already contains approved templates or that a particular graph is safe to modify.

## Confirmed environment

The Azure management metadata currently identifies:

- Cosmos account: `wbgpoc-knowledgegraph`
- Resource group: `wbg-poc-rg`
- API: Cosmos DB for Apache Gremlin (`GlobalDocumentDB`, `EnableGremlin`)
- Database: `wb_graph_db`
- Existing graphs: `vendor` and `small`
- Existing graph partition key: `/pk`
- A Gremlin private endpoint is approved. The local Windows lookup previously resolved the Gremlin hostname to a public IP; private connectivity is not yet verified.

**Before uploading:** the account owner must identify which graph is approved for the dummy RFP data and confirm it is safe to write there. Do not write to `vendor` or overwrite existing graph data. `small` is only a possible test target; it is not confirmed as disposable or authorized for this purpose. Do not retrieve, include, or send account keys in this handoff. Use the team's approved secret configuration and network path.

## What the agent needs from a lookup

The agent needs to find template versions by the requested country and work category, then return a stable template reference and download the exact matching Word file. For the current REST API, the lookup inputs are:

```json
{
  "country_code": "VNM",
  "category": "civil_works",
  "template_id": null
}
```

- `country_code`: uppercase ISO 3166-1 alpha-3 code.
- `category`: one of the current agent values: `civil_works`, `building_renovation`, `electrical_works`.
- `template_id`: optional exact choice when more than one eligible template is returned.

The partner's `sector` or `procurement_category` is **not** known to map one-to-one to these agent categories. Do not infer this mapping from labels alone. If partner requests use those fields, provide an explicit, reviewed mapping table (including unmapped values) or have the caller provide `category` directly.

## Proposed graph record for each template version

Use one vertex per immutable template version. A version is a separate record; do not overwrite an older version to publish a new one. Suggested Gremlin label: `RfpTemplateVersion`.

| Property | Type | Required | Meaning |
|---|---|---:|---|
| `pk` | string | yes | Cosmos graph partition key. Use a stable value such as `rfp-template:<template_id>` for all versions of that template. |
| `template_id` | string | yes | Stable ID across versions, lowercase kebab case; e.g. `vnm-civil-demo-001`. |
| `version` | integer | yes | Positive version number. |
| `country_code` | string | yes | ISO3 country code, uppercase; e.g. `VNM`. |
| `category` | string | yes | One of the current agent categories above. |
| `title` | string | yes | Human-readable document title. |
| `approval_status` | string | yes | `approved`, `draft`, `deprecated`, or another status defined by the owner. Only `approved` is eligible for normal lookup. |
| `is_demo` | boolean | yes | `true` for these synthetic test records. |
| `fictional` | boolean | yes | `true` for dummy data; do not present it as a real or official procurement document. |
| `source` | string | yes | Provenance, such as `Synthetic RFP Assist routing demo`; use a URL only when one actually exists. |
| `file_reference` | string/object | yes | Exact immutable file location/reference for this version. Prefer a Blob container plus blob name or another approved opaque storage reference. Never place a SAS token, key, or connection string in the graph. |
| `file_name` | string | yes | Exact `.docx` filename for the version. |
| `content_type` | string | recommended | For Word: `application/vnd.openxmlformats-officedocument.wordprocessingml.document`. |
| `effective_from` | string/date | recommended | Effective date in ISO 8601, if the dummy selection rules test effective dates. |
| `effective_to` | string/date/null | recommended | End date or `null` when not time-limited. |
| `created_at` | string/date-time | recommended | UTC ISO 8601 timestamp. |
| `content_sha256` | string | recommended | SHA-256 of the exact Word file, so the downloader can verify it. |

Example **illustrative dummy record only** (not a record observed in Cosmos):

```json
{
  "id": "vnm-civil-demo-001:v1",
  "label": "RfpTemplateVersion",
  "pk": "rfp-template:vnm-civil-demo-001",
  "template_id": "vnm-civil-demo-001",
  "version": 1,
  "country_code": "VNM",
  "category": "civil_works",
  "title": "Vietnam Road Works Demo Template",
  "approval_status": "approved",
  "is_demo": true,
  "fictional": true,
  "source": "Synthetic RFP Assist routing demo",
  "file_reference": {
    "container": "<owner-approved-private-container>",
    "blob_name": "rfp-templates/vnm/civil-works/vnm-civil-demo-001/v1/template.docx"
  },
  "file_name": "template.docx",
  "content_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "effective_from": "2026-01-01",
  "effective_to": null,
  "created_at": "2026-12-18T00:00:00Z",
  "content_sha256": "<sha256-of-uploaded-file>"
}
```

The example `id`, category, title, container, path and approval state are placeholders for a dummy fixture. In particular, `approval_status: "approved"` must only mean eligible **within an isolated demo dataset**; it is not real procurement approval. Keep `is_demo: true` and `fictional: true` on all dummy records and ensure the demo cannot be confused with production data.

### File handling

Cosmos Gremlin stores template metadata and a reference; it is not the Word-file store. Upload each `.docx` to the explicitly approved private file store (normally Blob Storage), with an immutable/versioned path, then put that exact reference and file hash on the graph vertex. The agent's download route should resolve the selected graph version to this exact file, verify the expected content type/hash where configured, and return the Word document. Do not store credentials or temporary signed URLs as durable graph properties. If the team has been asked to upload **only to Cosmos**, stop and ask where the Word binaries should live; a graph reference alone cannot supply a downloadable document.

## Lookup and version-selection rules to agree on

The read-only lookup should:

1. Match exact `country_code` and `category`; never substitute another country or category.
2. Exclude `draft` and `deprecated` versions. Only include `approval_status = "approved"`; for demo data, also require `is_demo = true` when running the dummy demo.
3. Apply any effective-date constraints only if the graph owner defines the date semantics and the caller's as-of date. Do not guess whether dates mean publication, approval, or legal effectiveness.
4. Return all eligible template IDs when more than one distinct template fits, allowing the agent to ask the user to choose. Do not silently choose among different templates.
5. For multiple eligible versions of the **same** template, use a graph-owner-approved rule. Recommended default: highest approved version effective on the requested as-of date. Do not assume the highest numeric version is approved or currently effective.
6. Return `template_unavailable` when no eligible match exists.
7. Use stable IDs and idempotent upserts for dummy loading. Preserve existing vertices/edges; do not bulk-delete or replace a graph.

Example conceptual Gremlin filter (adapt to the team's approved Gremlin client/parameterization; never accept arbitrary Gremlin text from the model):

```text
g.V().hasLabel('RfpTemplateVersion')
 .has('country_code', 'VNM')
 .has('category', 'civil_works')
 .has('approval_status', 'approved')
 .has('is_demo', true)
```

The lookup must then apply the agreed effective-date/version policy and return every eligible **template** candidate, not an arbitrary first vertex. The exact SDK, partition key requirements and traversal implementation belong to the service integration owner.

## REST compatibility

The current agent request and response fields are defined in `app/backend/agent.py`. Keep the request names and meanings unchanged:

- Request: `intent`, `message`, `conversation_id`, `country_code`, `category`, optional `template_id`, and draft fields.
- A clarification must reuse the `conversation_id` returned by the previous response.
- Existing template response fields: `template_id`, `version`, `country_code`, `category`, `title`, `download_path`, `fictional`.
- Existing download route: `GET /api/rfp/agent/templates/{template_id}/versions/{version}`.
- Existing selection response can include `template_options` if the caller must choose among several matches.

Map graph properties into those existing field names. Keep `download_path` as the API route, not a Cosmos URL or a Blob credential-bearing URL. If the caller needs graph provenance in the REST response, propose an **optional additive** `source` field and get API owner agreement first; do not rename or remove existing fields. The graph's approval state and file reference are required for safe lookup/download even if they are not exposed in the response.

## Minimum dummy-data delivery requested

Please provide:

1. The target database and **confirmed target graph name** (choose `small` only after its owner confirms it is a safe test graph; do not use `vendor` without explicit approval).
2. At least one complete VNM record for each work category needed by the first demo. If only road/civil works is being tested, provide at least one `VNM` + `civil_works` record and its matching `.docx`.
3. A second version or second distinct matching template only if the team wants to exercise version selection or the agent's multiple-choice clarification.
4. The Word file(s), exact private storage references, content hashes, and the source/provenance value.
5. The meaning and owner of `approval_status`, who can mark a template approved, and whether the dummy graph is isolated from operational records.
6. The effective-date and version-precedence rule, including how to handle two approved versions or multiple approved templates for the same country/category.
7. Any `sector` / `procurement_category` to agent-`category` mapping, if the partner will not send the agent category directly.
8. A read-only sample lookup result for VNM showing the actual returned `template_id`, `version`, `title`, `source`, `approval_status`, and exact file reference; do not include credentials.

## Explicit questions before connecting

- Which existing graph is approved for the dummy RFP dataset: `small`, `vendor`, or a separately approved graph to be provisioned by the owner?
- Does the graph owner confirm that this is a Gremlin graph and approve the proposed vertex label/property names, or is an existing graph schema already defined?
- What is the authoritative approval rule, version selection rule, and effective-date interpretation?
- Where will the `.docx` binaries be stored, and what stable, non-secret reference can the local/hosted API resolve?
- Should template provenance (`source`) be added to the existing REST response as an optional field, or returned only in tool/API logs for now?

Until these answers and a read-only sample traversal are available, the local fictional fixture remains the only verified template result. No graph writes or cloud data reads are performed by this handoff document.
