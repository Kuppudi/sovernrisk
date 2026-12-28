# Country RFP Template Build Plan

**Status:** Local Word pilot built and tested. Azure persistence and automated response checking are deferred.
**Date:** 2026-12-18

## Goal

Create an editable Word (.docx) demo library of five construction project pairs per confirmed country. Each pair uses a distinct, publicly documented World Bank-financed project as context. The templates are original demo documents—not official World Bank solicitations, approved SPDs, or reproductions of source documents. See the [pilot download index](app/artifacts/COUNTRY_TEMPLATES.md).

The pilot covers Vietnam (VNM) and India (IND): five construction projects each, with one buyer solicitation and one paired vendor response per project (20 DOCX files). The vendor responses include an illustrative technical approach and leave real vendor, staffing, pricing and commitment fields blank. The confirmed expansion adds IDN, PHL, KHM, LAO and THA, for 70 documents across seven countries.

## Findings that constrain the design

- The selected account is the existing Cosmos DB for NoSQL account `wbgpoc-cosmosdb`; the selected database is `wgi_wdi`. No separate database will be created.
- Read-only Azure metadata currently shows an `invoices` Cosmos container with partition key `/tenant_id`, alongside existing VEGA/report containers. The invoice application uses `kind = "invoice-document"` to filter its records and expects `/tenant_id`; avoid changing its container, partition key, records, or settings.
- A Cosmos container cannot be renamed in place. Treating `invoices` as a broader namespace would mean retaining its name and adding app/type labels or prefixes; a true rename would require creating another container and migrating records/configuration.
- The current RFP API still selects and serves its fictional fixtures. The new project-based library is a separate offline artifact; the API does not expose it, call the six specialist tools, or save generated DOCX files to Blob/Cosmos.
- The existing Invoice Assistant separates files in Blob Storage from metadata in Cosmos DB. Its Blob and Cosmos container names come from configuration. The actual configured Blob container name has not been inspected in this planning pass.

## Storage options

### Option A — Reuse Cosmos `invoices` (fewest new resources)

Write RFP records into the existing `invoices` container using the existing partition key and a distinct discriminator such as `kind: "rfp-template"` / `kind: "rfp-draft"`, plus `app: "rfp-assist"`, `schemaVersion`, country/project IDs, and version metadata. Use RFP-specific ID prefixes. Keep invoice records under their existing `kind: "invoice-document"` and leave invoice code/configuration unchanged.

**Trade-off:** no new Cosmos container, but RFP and invoice documents share a container, partitioning and throughput. Future readers must always filter by the RFP discriminator.

### Option B — Add one Cosmos container to `wgi_wdi` (recommended)

Create a dedicated `rfp_assist` container inside the existing database only. Store template manifests, generated-draft metadata, versions, provenance, and status there using a `record_type` discriminator. Select and verify its partition key before creating it; `/country_code` is a simple demo candidate because every template/draft is country-scoped. This keeps invoices untouched and makes the dataset easy to inspect and remove independently.

**Trade-off:** one additional container resource and its existing-account throughput/cost implications; no additional database or Cosmos account.

### Option C — Rename/rebrand the existing invoice namespace (not recommended)

A Cosmos container rename is not an in-place operation. It would require a replacement container, record migration, configuration changes, and regression testing of the invoice routes. For a demo, a clearly labeled RFP container or type discriminator is simpler and safer.

### Blob files

Keep template and generated DOCX binaries in Blob Storage, with predictable paths such as `rfp-assist/templates/{country}/{template-id}/v1/template.docx` and `rfp-assist/drafts/{country}/{draft-id}/v{version}/draft.docx`. Keep content hashes, source IDs, project IDs, and Blob paths in Cosmos—not credentials or signed URLs. Prefer a dedicated Blob container if one already exists or is approved; otherwise use an `rfp-assist/` prefix in the confirmed existing container. Do not mix RFP files into an invoice prefix without an explicit choice.

## Implementation sequence (after decisions)

1. **Confirm scope and document intent.** Lock the country list, whether five means five distinct project-anchored templates per country, and whether the documents are buyer-issued RFP/RFB packages or vendor response proposals. Confirm whether each should be a standalone editable DOCX or whether a reusable master plus project-specific copies is desired.
2. **Verify public project anchors.** For each country, identify five distinct World Bank-financed projects using official World Bank project pages/API and public procurement-plan/notice records where available. Record project ID, country, title, objective, sector, dates/status, source URL, and retrieval date. Do not invent project facts or imply the Bank itself is always the procuring entity.
3. **Map projects to template families.** Select varied, evidence-supported works/services/goods categories from actual projects. Each template should contain clear editable placeholders for buyer/implementing agency, scope, deliverables, location, timetable, eligibility/qualification, evaluation, pricing, environmental/social requirements, contract/payment terms, and annexes. Any unverified project-specific amounts, deadlines, quantities, thresholds, or contract clauses remain `[PROJECT INPUT REQUIRED]`.
4. **Draft original, clearly labeled demo documents.** Use original wording and structure, cite the public project sources in a source-notes section, and label every DOCX as `DEMO TEMPLATE — NOT AN OFFICIAL WORLD BANK DOCUMENT`. Do not copy a World Bank SPD or imply the templates are approved, legally complete, or issued by the World Bank. Confirm source-use rules before incorporating any official form text.
5. **Add metadata and stable IDs.** Use ISO3 country codes and the World Bank project ID in the template metadata. Keep each version immutable; include `record_type`, `app`, `schemaVersion`, `is_demo`, `fictional_template`, source references, Blob path, SHA-256, created timestamp, and version. Mark unverified commercial/procurement terms as placeholders rather than facts.
6. **Implement local document generation and editing first.** Add/extend backend routes to list/select template versions, download DOCX, generate an editable draft from user-provided project details and approved evidence, and save edits as a new version. Keep the existing REST behavior compatible and ensure missing fields are returned explicitly.
7. **Add optional Cosmos/Blob persistence.** Reuse the existing key-based settings and clients, but target the confirmed `wgi_wdi` database and chosen RFP container/prefix. Keep writes opt-in, idempotent and versioned. No database or account creation, container rename, data deletion, App Service deployment, or public-access change is part of the plan.
8. **Test and report.** Test template metadata/schema, country/project/source matching, DOCX opening/editability, stable versions and hashes, missing-field placeholders, source links, and that invoice records/routes remain unaffected. Report exactly what was tested locally versus any cloud-connected behavior.

## Confirmed delivery boundary

Generate standalone editable Word files and a local manifest. The existing API fixture, editing workflow, and invoice workflow stay unchanged during this slice. Later persistence will use a separate `rfp_assist` container in `wbgpoc-cosmosdb` → `wgi_wdi`, and an `rfp-assist/` prefix in the existing Blob container. Confirm the Blob name and partition/throughput settings before provisioning. No Azure writes in this slice.

## Proposed response-checking workflow (not implemented)

- **Separate three questions:** Did the response address the buyer's requirement? Does cited evidence support the vendor's claim? Did a human accept the response? One answer does not imply the others.
- **Use the controlling sources.** Pin the solicitation and addenda versions for requirements. Require vendor-provided evidence for claims about qualifications, named staff, commitments and experience. World Bank project records establish context only, not vendor qualifications or package requirements.
- **Check deterministic items first:** required fields, IDs, placeholders, dates, currency, totals, and whether a citation points to an in-scope source and location. Then let the model propose a claim-to-evidence match with a short explanation and exact evidence reference. A resolving citation does not prove that the cited text supports the claim.
- **Use review statuses, not a hallucination probability:** Supported, Partially supported, Unsupported, Contradicted, Not assessed. Show counts and the underlying findings; do not treat model self-confidence or evidence coverage as proof of correctness. A draft can be saved with flags. Unresolved mandatory claims should block marking the draft ready for submission; a reviewer resolves them. No automated submission, qualification, ranking or awards.
- **Decisions for the next implementation:** who can resolve or override flags (recommend procurement lead with a recorded reason), and which claims are mandatory for the readiness gate (recommend using the solicitation and addenda, not a fixed model threshold). Evaluate the checker on seeded cases including missing, mismatched and contradictory citations before any score is shown. These decisions do not block the local template pilot.

## Approval gate

The approved local pilot does not create or rename databases/containers, upload to Blob, write Cosmos records, or deploy. Those actions remain outside this delivery.
