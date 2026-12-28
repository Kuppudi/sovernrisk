# RFP Assist checker and specialist-tool implementation path

## Current local checker

The local template checker compares the 20 generated DOCX files with the checked-in project catalog and version manifest. Deterministic checks cover document hashes, project ID, country, project title, approval date, source URL, non-official demo marking, project pair links, and matching requirement IDs. It extracts every `[PROJECT INPUT REQUIRED: ...]` marker and lists missing fields. A draft can be produced while incomplete; it is not ready until the fields are completed and the document is reviewed.

Optional `--live` review uses the existing Azure OpenAI settings via `FoundryChatModel`. It receives only the catalog's project ID/country/title/approval date and the local generated demo documents. The model may flag text that could be mistaken for verified project or vendor facts. It cannot browse, cannot validate procurement facts not present in the catalog, and cannot produce a trustable probability of correctness. Its quotes and evidence field names are validated; the result remains advisory and requires human review. Live model testing is separate from unit tests.

See the [live pilot report](app/artifacts/country-templates/checker-report.md) for all 20 templates. Live mode stops before sending any text if local validation fails. Missing placeholders are reported individually, including the requirement ID for each incomplete response row.

The checker currently checks the generated template set, not arbitrary filled response uploads. To review a response later, add a local/API input path that accepts the edited document, pins its exact solicitation and addenda versions, and runs deterministic field checks followed by the same evidence-bounded LLM review.

## Six specialist functions mentioned in the design

These are desired backend-callable read-only functions, not functions implemented in this repository. Their data source, server/transport, authentication, and exact response schemas still need confirmation. Do not have the model issue direct Cosmos queries or invoke tools autonomously; backend code should validate inputs, call the chosen tools, and pass normalized results as evidence.

| Function | Proposed inputs | Intended results |
| --- | --- | --- |
| `country_overview(country)` | ISO3 country code | Country profile indicators with dates, source IDs, URLs and caveats |
| `compare_countries(metric)` | Allowlisted metric and an explicit country set | Comparable dated values, units and sources; avoid silently changing the requested cohort |
| `search_reports(query, country, top_k)` | Query, ISO3 country and bounded result count | Report excerpts with report ID/title, page, URL, publication date and exact text |
| `find_vendors(country, sector, procurement_category, limit)` | Country plus allowlisted sector/category and bounded limit | Vendor identity/profile references with source and data freshness; not a prequalification judgment |
| `list_awards(country, sector, procurement_category, sort, limit, offset)` | Country/category, allowlisted sort, bounded pagination | Historical award records and source links; not endorsement or proof of current qualification |
| `vendor_profile(vendor, limit)` | Stable vendor ID/name and bounded result count | Dated profile details with field-level sources; distinguish missing from negative evidence |

Normalize tool outputs into a shared envelope: tool name, request/filters, record/source ID, country/project/vendor ID where applicable, observation/publication date, retrieval date, exact data or excerpt, source URL/page, and caveats. Preserve nulls and do not synthesize missing facts. Add schema tests using fixtures before connecting a live endpoint.

## Implementation sequence

1. **Agree on the source contract:** provide the non-secret MCP server or HTTP/Python integration endpoint, tool schemas, auth mechanism, paging/rate limits, data freshness and source rights. Keep credentials in ignored server-side environment configuration; do not put them into prompts or chat.
2. **Implement read-only backend clients:** typed request/response models, allowlisted arguments, timeouts, redacted errors, pagination limits, provenance normalization, and mocked tests for every tool. Check each integration separately before composing multi-tool workflows.
3. **Build the evidence registry:** cache only with a documented freshness policy; pin retrieved source versions per draft, preserve exact report excerpts/pages and stable IDs, and show where each factual field came from.
4. **Build draft generation:** use the approved template and gathered tool results. The Azure model can phrase only evidence-backed material; unknown values remain `[NEEDS INPUT: ...]`. Keep vendor claims separate from public project and country context.
5. **Build response checking:** parse an edited DOCX, extract its response/claims, compare requirement coverage against the selected solicitation/addenda, validate citations resolve to pinned sources, run exact/deterministic checks, then request claim-level support flags from Azure OpenAI over only the cited passages. Preserve quote, source ID/page and reason for each flag.
6. **Keep a human review ledger:** the user is the sole reviewer during testing. Store the original result, reviewer decision, optional correction and reason as append-only history. Do not let the model clear flags, approve eligibility, score bidders, award work, or submit the document.
7. **Build an evaluation set:** use reviewed examples with expected claim statuses, positive/negative/missing/contradictory citations, wrong project/version and prompt-injection cases. Separate prompt-tuning examples from a held-out test set. Report precision/recall by status and citation correctness; do not report an LLM self-confidence as a calibrated correctness probability.
8. **Connect storage only after authorization:** upload immutable DOCX and evidence files under the agreed existing Blob prefix; store version/provenance/check status in the separate RFP container in `wgi_wdi`. No database/container creation, resource changes or cloud writes are part of the current local checker delivery.

## Readiness rule

Generation is allowed with missing data. The checker returns all unfilled fields in a user-action list and labels the document incomplete. A reviewer can provide details to the agent, edit the Word file, and request a check again. During testing, only the user may resolve a finding; record any override with reviewer identity and reason. A document is not ready until required blanks are filled, flags are resolved, and the user has reviewed the exact final version. Final submission/approval remains a separate human action.