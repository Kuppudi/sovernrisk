# Construction Procurement and Invoice Workspace

Status: product research and access design; no feature implementation is
authorized by this document.

## Product direction

Create an owner-side workspace for construction procurement that can support
the full lifecycle from solicitation drafting through bid evaluation, award,
contract administration, and invoice handling. Which screens and actions a user
sees depend on their assigned project role and their relationship to the
procurement (buyer, bidder, or contractor).

Support both sides of the invoice workflow:

- **Accounts payable (AP):** receive and review contractor or supplier invoices
  against an awarded contract, purchase order, schedule of values, approved
  change orders, progress evidence, and prior invoices.
- **Accounts receivable (AR):** let a contractor draft its own progress invoice
  from its awarded terms and confirmed work, then review and export an approved
  version.

Keep procurement, vendor bidding, and invoicing in one project context while
keeping their permissions and approval steps separate. An awarded bid may seed a
contract baseline, but it must not by itself authorize an invoice, payment, or
change to contract terms.

This is distinct from the supplier-side [RFP Response Assistant](../use-cases/rfp-response-assistant.md),
which reads an RFP and helps a supplier prepare a response. It also extends the
current [Invoice Assistant architecture](../invoice-assistant/architecture.md):
that design covers invoice document review and invoice drafting, but does not
yet define matching construction invoices to a contract, schedule of values, or
approved change orders.

## Initial reference case

Use the World Bank-financed Georgia highway procurement as the first large
contract research case. This is a **Request for Bids (RFB) for Works**, not a
generic construction RFP. The notice identifies the Roads Department of Georgia
as Employer and contracting authority; World Bank and Asian Infrastructure
Investment Bank financing are involved. The World Bank is not the contract
buyer in this notice.

The World Bank project page lists project P513957 as Active. The procurement
notice OP00476300 was published December 10, 2026, showed a January 18, 2027 bid
deadline, and was marked Published when checked December 16, 2026. Recheck the
notice before using it as a live opportunity.

The two lots provide a useful complex-project test: approximately 30.82 km of
four-lane road works, 10 million m³ of earthworks, 777,528 m² of concrete
pavement, three interchanges, and 22 bridges across both lots. Each lot has a
900-day construction period and a five-year defects notification period. The
notice describes a two-envelope process without prequalification, 50/50 rated
criteria and cost weighting, lot-specific qualification thresholds, cash-flow
capacity, similar-project experience, and environmental and social risk
experience. These details make it a good test for package/lot access, separate
technical and financial submissions, qualifications, evaluation stages,
multi-year milestones, and progress-invoice controls.

This is a research case, not a template to copy or a claim that the product is
approved by the World Bank. The World Bank's current [Project Procurement
Framework](https://www.worldbank.org/ext/en/what-we-do/project-procurement/framework)
provides official Regulations and Standard Procurement Documents (SPDs),
including Works documents. Use the applicable official documents as references
for this case; use other source packages to keep the product broad across
construction procurement.

Sources checked December 16, 2026:

- [World Bank project P513957](https://projects.worldbank.org/en/projects-operations/project-detail/P513957)
- [World Bank procurement notice OP00476300](https://projects.worldbank.org/en/projects-operations/procurement-detail/OP00476300)
- [World Bank Project Procurement Framework and SPDs](https://www.worldbank.org/ext/en/what-we-do/project-procurement/framework)

## Construction coverage

Keep the core project and procurement model broad. The first experience may use
large civil infrastructure, but the data model should be configurable for:

- Vertical construction: commercial, residential, institutional, and public
  buildings.
- Civil and transportation: roads, bridges, rail, airports, ports, and transit.
- Water and environmental: water, wastewater, drainage, flood protection, and
  remediation.
- Industrial and energy: plants, utilities, renewable energy, and process
  facilities.
- Building systems and specialty trades: electrical, mechanical, plumbing,
  controls, fire protection, envelope, interiors, and site work.

Research must establish which project delivery models, contract forms, trade
codes, pricing schedules, and jurisdiction-specific requirements belong in the
first release. Avoid assuming one jurisdiction or contract family is universal.

## Personas and access

Personas describe work responsibilities. Product permissions are assigned as
composable roles within an organization and scoped to a project, procurement,
contract, or invoice. A person can hold several roles, but access follows the
assigned scope rather than job title alone.

| Persona / role | Main tasks | Access |
| --- | --- | --- |
| Organization administrator | Set up the company workspace, invite users, assign roles, configure retention and templates. | Manage membership and workspace settings. Project bids, evaluation scores, and invoice records require separate grants; administrator status alone does not reveal them. |
| Owner / project sponsor | Approve project goals, procurement strategy, budget, evaluation plan, and award. | Read project records; approve designated scope, budget, issue, award, and contract decisions. No automatic access to every vendor's private working files. |
| Procurement lead | Build the solicitation, publish approved versions, issue addenda, manage questions, monitor submissions, and coordinate evaluation. | Edit draft procurement documents; publish only after required approvals; see bid receipt status. Access to sealed bid content follows the opening and evaluation rules. |
| Technical author / design consultant | Define scope, technical specifications, drawings, interfaces, deliverables, quality, testing, and commissioning. | Edit assigned technical sections and review technical submissions. No access to commercial submissions unless separately assigned. |
| Estimator / cost engineer | Prepare quantities, schedules of values or bid schedules, allowances, alternates, unit rates, and cost comparisons. | Edit assigned estimate and pricing forms; see commercial bids only when authorized for the commercial evaluation stage. |
| Technical evaluator | Review assigned technical submissions against published criteria and record evidence-based scores. | Read assigned technical submissions and criteria; submit or revise scores during the evaluation window. Cannot edit bids or access unopened price submissions. |
| Commercial evaluator | Review pricing forms, arithmetic, rates, alternates, and commercial exceptions. | Read assigned commercial submissions only after the applicable release gate; record checks and scores. Cannot change the bidder's submission. |
| Evaluation chair / compliance reviewer | Coordinate evaluation, conflicts, eligibility, required forms, clarifications, and decision records. | Read assigned evaluation evidence and scores; manage evaluation workflow. Sensitive documents are limited to assigned procurement and approved stage. |
| Bidder organization administrator | Manage the vendor's participants and submit a response to an invited or public procurement. | Read the released solicitation and addenda; submit and manage only that bidder's own response and clarification questions. Cannot see other bids or internal evaluation. |
| Bidder contributor | Prepare assigned technical, commercial, qualification, or compliance response sections. | Read shared solicitation materials and assigned response workspace; edit only assigned sections. Cannot submit on behalf of the bidder unless granted submission authority. |
| Contract administrator | Maintain award documents, executed contract, purchase orders, schedule of values, insurance/bond records, and approved changes. | Read the award record; edit contract administration records within delegated authority; expose only the bidder's own awarded terms to that vendor. |
| Project manager / field engineer | Track work packages, milestones, quantities, progress, inspections, and supporting evidence. | Read awarded contract and project records; enter and certify assigned progress evidence. Cannot change bid prices or approve payment solely by entering progress. |
| AP processor / invoice reviewer | Capture incoming invoices, link vendor and project, check PO/contract/SOV references, and route exceptions. | Read assigned invoices and the minimum contract baseline needed for review; correct extraction with provenance; flag discrepancies. Cannot release payment. |
| AP approver / finance controller | Approve or reject payable records and resolve finance exceptions. | Review the invoice, supporting evidence, project certification, and exception history; approve within delegated limits. Separate from invoice preparation where feasible. Payment execution remains a separate integration and authorization. |
| AR invoice preparer | Draft the contractor's outgoing progress invoice from its own awarded contract, approved changes, work evidence, and customer details. | Create and edit that seller organization's invoice draft; read only the relevant contract and project references; cannot approve the version they prepared. |
| AR invoice approver | Review and approve outgoing invoice versions for export. | Read invoice draft, calculation, terms, and source evidence; approve or return for changes. Approval pins the exact version. |
| External customer / owner reviewer | Receive a contractor's approved invoice and respond to requests or disputes if a portal is later included. | See only invoices and evidence explicitly shared with their organization. No access to internal notes, other customers, or competing bids. |
| Auditor / read-only reviewer | Inspect procurement and finance history, decisions, and evidence for an authorized review. | Read assigned records and immutable audit history; cannot edit or approve. Access is time-bound and scoped to the review. |

### Access rules

1. **Scope every request:** organization membership → project → procurement or
   contract → lot/package → document or invoice. Check both role and the user's
   buyer/vendor relationship on the server.
2. **Keep bidders isolated:** vendors see released solicitation versions and
   their own submissions, clarifications, award notice, contract, and invoices.
   They never see competitor files, internal notes, scores, or draft evaluations.
3. **Preserve sealed-stage separation:** where a process uses separate technical
   and financial envelopes, technical evaluators cannot see financial content
   before the defined gate. Only authorized evaluators can open relevant
   submissions, and every access is logged.
4. **Separate preparation and approval:** publishing a solicitation, issuing an
   award, certifying progress, approving an AP invoice, and approving an AR
   invoice are distinct actions with delegated roles and an audit record.
5. **Restrict the agent to the user's view:** retrieval, generated drafts,
   citations, and tool actions inherit the requesting user's project and document
   permissions. The agent cannot expose hidden bid or invoice data through a
   summary or comparison.
6. **Treat generated content as a draft:** the agent may extract, draft, compare,
   and flag evidence. It does not issue solicitations, select an awardee, certify
   construction progress, approve invoices, or execute payments autonomously.

## RFP, bid, award, and invoice flow

1. Create a project and choose the procurement family, delivery approach, work
   packages/lots, jurisdiction, and approval plan.
2. Draft the solicitation from approved project scope, specifications, drawings,
   schedule, pricing forms, qualification requirements, evaluation criteria, and
   contract documents. Keep source references and unresolved fields visible.
3. Approve and publish a version. Vendors receive only the published package;
   addenda create a new version and require bidder acknowledgment.
4. Receive each bid into a private vendor submission. Record timestamp, version,
   lot, and completeness. Keep technical and financial sections separate where
   the solicitation requires it.
5. Evaluate assigned submissions using the published criteria. Store individual
   evidence and scores, conflicts, clarifications, and decisions.
6. Record the approved award and contract baseline: vendor, project, lot,
   contract/PO references, price schedule, schedule of values, milestones,
   payment terms, retainage rules, and approved change orders.
7. For AP, extract an incoming invoice and compare it to the relevant baseline,
   prior invoices, approved change orders, certified progress, and required
   supporting records. Show exceptions for human review.
8. For AR, prepare a seller-side invoice from the contractor's awarded terms and
   confirmed progress. Recalculate totals deterministically, preserve evidence,
   and require a separate reviewer to approve the exact version.

## Research still required

- Interview procurement, estimating, engineering, project controls, field,
  contract administration, AP, AR, finance, legal/compliance, and vendor users.
- Compare at least one additional WBG Works package with a vertical-building
  package and a non-WBG commercial or public-owner package. Record differences
  in document structure, delivery model, evaluation, pricing, award, and payment.
- Obtain a complete sanitized lifecycle sample: solicitation and attachments,
  addenda/Q&A, technical and commercial bids, evaluation, award, executed
  contract, schedule of values, approved change order, progress evidence, AP
  invoice, and contractor AR invoice.
- Determine how project codes, procurement lots, work breakdown structures,
  purchase orders, schedule-of-values rows, units, currencies, tax, retainage,
  change orders, and invoice periods link together.
- Confirm whether vendors need a portal in the first version or whether the
  initial workflow is internal with controlled file exchange.
- Have qualified reviewers map jurisdiction-specific requirements and determine
  which standard forms can be referenced, licensed, or adapted.
- Validate access behavior with multi-organization scenarios, sealed bids,
  shared joint ventures/subcontractors, reassigned staff, and invoice disputes.

## Candidate first-release boundary

Research whether the first release should support one owner/GC organization, one
large Works procurement with multiple lots, invited/public vendor submissions,
human-controlled evaluation, a recorded award baseline, and both AP and AR
invoice workflows. Keep industry-specific requirements configurable so the same
workspace can later cover building, civil, industrial, and specialty-trade
projects. Do not claim WBG compliance or automate award/payment decisions.
