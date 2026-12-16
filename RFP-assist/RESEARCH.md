# Research: World Bank and Cognizant Procurement-to-Invoice Workflows

Sources checked December 16, 2026. This is a product-research summary, not a
procurement, legal, or accounting determination for a specific contract.

## Graph architecture choice

A knowledge graph is the domain model of entities, relationships, source
provenance, and versions; it does not require a separate graph-vendor product.
For the Azure-first product baseline, use Cosmos DB for NoSQL to hold a
rebuildable graph projection and the `azure-cosmos` SDK. Microsoft documents an
[AI knowledge-graph pattern for Cosmos DB for NoSQL](https://learn.microsoft.com/en-us/azure/cosmos-db/gen-ai/cosmos-ai-graph).
This is an application-managed JSON graph, not an RDF/SPARQL endpoint.

Model relationships from project requirements through bidder responses,
evidence, evaluation, award, contract, change orders, progress, and invoices.
Keep source documents in Blob Storage, reviewed workflow records in Cosmos DB,
and keyword passage recall in Cosmos DB for the first slice. Use graph queries
to locate related records; use API code for access checks and financial
calculations. Evaluate Azure AI Search only if a usable resource exists and
retrieval evaluations show Cosmos is insufficient. Compare the prototype graph
results against direct queries of the workflow records. If measured query needs
justify a native property graph,
evaluate [Azure Cosmos DB for Apache Gremlin](https://learn.microsoft.com/en-us/azure/cosmos-db/gremlin/overview)
before considering a separately hosted GraphDB deployment.

See [the Azure-first technology baseline](TECH_STACK.md) for SDK choices and
the graph authorization rules.

## World Bank-financed construction procurement

### Reference project

The initial case is the Trans-Caspian Transport Corridor – Georgia Accessibility
and Transport Enhancement Project. Its project page lists P513957 as Active.
The related OP00476300 notice is an international **Request for Bids (RFB) for
Works** for two highway lots, with the Roads Department of Georgia as Employer
and contracting authority. The project is financed by the World Bank and AIIB;
the World Bank is not the contracting buyer. The notice showed a January 18,
2027 submission deadline when checked December 16, 2026. It uses a two-envelope
process without prequalification and describes 50% rated criteria / 50% bid
cost weighting. See the [project page](https://projects.worldbank.org/en/projects-operations/project-detail/P513957)
and [procurement notice](https://projects.worldbank.org/en/projects-operations/procurement-detail/OP00476300).

### From requirement to issued bid package

The World Bank's [Project Procurement Framework](https://www.worldbank.org/ext/en/what-we-do/project-procurement/framework)
provides regulations, guidance, and Standard Procurement Documents (SPDs).
The Works RFB SPD organizes the package into:

- Bidding procedures: Instructions to Bidders, procurement-specific Bid Data
  Sheet, evaluation and qualification criteria, bidding forms, eligible
  countries, and fraud/corruption provisions.
- Works requirements: scope, specifications, drawings, supplemental
  information, and environmental/social requirements.
- Contract conditions and forms: general and project-specific conditions,
  contract data, notice/award forms, contract agreement, and applicable
  securities.

The project-specific BDS and evaluation section must determine the applicable
requirements, thresholds, forms, ratings, and required evidence. The product
must not turn every SPD field into a mandatory requirement for every project.

### What the bidder submits

For the two-envelope Works RFB pattern, the **technical part** generally
contains:

- Letter of Bid – Technical Part.
- Bid security or bid-securing declaration, if required.
- Written authorization for the person signing the bid.
- Eligibility and qualification forms with supporting evidence.
- Technical proposal demonstrating conformity with the Works requirements.
- Environmental/social declarations and the local-labor method statement when
  required by the applicable SPD/BDS.
- Any additional documents specified in the BDS.
- For a joint venture: the signed JV agreement, or the permitted letter of
  intent plus proposed agreement.

The **financial part** generally contains:

- Letter of Bid – Financial Part.
- Priced Bill of Quantities and other required pricing schedules, including
  currencies and discounts in the requested structure.
- Financial part of an alternative bid only when alternatives are allowed.
- Any additional documents specified in the BDS.

The Works SPD says the technical part must not contain bid-price information.
This is both a submission rule and a system access rule: store the technical and
price envelopes separately and enforce the opening gate in backend permissions.

### Evidence that supports qualification and evaluation

The exact evidence list comes from the project's Section III and BDS. Common
form families in the Works SPD include ELI-1.1/1.2 (bidder and JV identity),
CON-2 (non-performance/litigation), CON-3 (environmental/social performance),
CON-4 (SEA/SH), FIN-3.1 through FIN-3.4 (financial position, turnover,
financial resources, and current commitments), EXP-4.1 and EXP-4.2(a) through
(c) (general/specific experience, key work activities, and ES experience),
PER-1/PER-2 (key personnel schedule and resumes), and EQU (equipment).
Supporting evidence may include:

- Company registration/incorporation records, authorized signatory evidence,
  JV documents, and subcontractor disclosures where required.
- Audited financial statements, bank or credit evidence, turnover schedules,
  and a current-work/commitments schedule.
- Client certificates or contract records showing similar work, value, role,
  dates, completion status, and physical quantities or production rates.
- Resumes, qualifications, availability commitments, and equipment ownership,
  lease, or access evidence for required personnel and equipment.
- Environmental/social declarations and project-specific management plans or
  method statements requested in the procurement documents.
- Signed technical method, work schedule, quality, safety, and other technical
  responses mapped to the published evaluation criteria.
- Bid security and signed declarations required by that specific RFB.

For the Georgia highway reference, the published notice gives lot-specific
cash-flow and turnover thresholds, similar road/bridge contract requirements,
and experience volumes for concrete pavement, earthworks, bridges, and
environmental/social risk management. For example, it lists cash-flow capacity
of USD 14.2 million for Lot 4 and USD 8.8 million for Lot 5, and average annual
construction turnover of USD 85.1 million and USD 52.4 million respectively.
Those are examples from this notice, not default product thresholds. Bidders
must show evidence against the actual RFB thresholds; the full bidding document
controls the exact forms and acceptable evidence.

### Evaluation and award

An application should represent evaluation as stages, not a single model score:

1. Confirm timeliness, signed forms, bid security if required, eligibility, and
   substantial responsiveness.
2. Apply the published pass/fail qualification criteria, such as financial
   capacity, current commitments, similar contract experience, key activities,
   personnel/equipment, and required declarations.
3. Evaluate the technical proposal and any published rated criteria. Preserve
   evaluator, criterion, score, rationale, and source evidence.
4. Open and evaluate financial bids only at the gate defined by the procurement
   method. Perform arithmetic correction, currency/discount treatment, and
   price analysis according to the RFB.
5. Apply the published technical/price weighting, record the most advantageous
   bid recommendation, then complete required notices, standstill, complaints,
   and approvals.

The chatbot may help find evidence and identify omissions; it must not determine
eligibility, silently alter scores, or select the awardee.

For the September 2025 Works SPD, successful-bidder steps include a request for
beneficial-ownership information, return of the signed Contract Agreement within
28 days, and Performance Security within 28 days. Environmental and Social
Performance Security is due if required in the BDS. The SPD also supplies forms
for Letter of Acceptance, Contract Agreement, Performance Security, ES
Performance Security, Advance Payment Security, and Retention Money Security.
The latter securities apply only when required by the project contract data.
The [current Works RFB SPD](https://thedocs.worldbank.org/en/doc/fde19a98787493be6fc7abbc06508108-0290012025/original/SPD-RFB-Works-with-SEASH-disqualification-2Envelope-Sep-2025.docx)
contains the controlling form and clause details for its use case.

### Contract administration and invoice flow

The Works SPD references FIDIC Red Book general conditions plus project-specific
particular conditions. Payment terms, measurement, currencies, payment
certificates, retention, advance recovery, allowable materials, and timing must
be read from the executed contract and its data; they are not universal RFP
defaults.

For product research, model a contractor's progress payment as a **payment
application/certification workflow**, which may also require a tax invoice:

1. Contractor submits the period application against contract and BOQ/SOV lines.
2. Application identifies work completed this period, prior certified amounts,
   approved variations, payable materials if allowed, deductions, advance
   recovery, retention, taxes, and the amount requested.
3. Project/engineering staff verify measurements, progress, inspections/tests,
   and required supporting evidence; the designated contract administrator or
   engineer certifies or returns the application.
4. AP checks the invoice/certificate against the approved contract baseline,
   PO, change orders, prior billings, payee, currency, and required tax details.
5. An authorized finance approver resolves exceptions and approves payment
   through a separate controlled process.

The product should retain the exact contract clause and source evidence for
each check. The actual contract and local tax rules decide whether an invoice,
interim payment application, engineer's certificate, or a combination is
required.

## What Cognizant publicly documents

Cognizant's [supplier information page](https://www.cognizant.com/us/en/information-for-suppliers)
describes its Global Procurement function as selecting and vetting suppliers,
putting agreements in place, and managing supplier relationships across
categories. It directs prospective suppliers to NectariQ registration, while
stating that registration is not automatic qualification or a guarantee of
work. Cognizant says it uses the Ariba Network for supplier purchase orders and
invoice transactions.

The public page says suppliers should invoice against approved purchase orders
and notes that payment terms are set during onboarding; it describes Net 90 as
the general term. The [North America invoice guide](https://www.cognizant.com/en_us/general/documents/invoice-submission-guidelines-north-america.pdf)
lists a Cognizant employee ID, US tax ID or Canadian GST number, PO number when
applicable, invoice/supporting attachments, and regional submission routes. It
states a seven-business-day submission window measured from invoice date,
whereas the general supplier page describes seven business days from shipment
or service completion. Treat timing as region/PO-specific and configure it from
the applicable terms, rather than hardcoding one global rule.

Cognizant's [supplier policies](https://www.cognizant.com/us/en/information-for-suppliers/policies-guidelines)
also publish conduct, occupational health and safety, environmental, and
supplier-diversity expectations. These are useful examples for supplier
onboarding and compliance evidence, but they are not a construction RFP scope
or evaluation scorecard.

I did not find a public Cognizant construction RFP template or internal bidder
scoring rubric in the official sources checked. Internal procurement templates
and evaluation forms should be used only if an authorized, sanitized copy is
provided.

## Implications for RFP Assist

- Provide a configurable builder that distinguishes RFB/ITB, RFP, qualification,
  and commercial request processes. The WBG reference is an RFB for Works.
- Make every qualification and scoring item a criterion with a value, unit,
  pass/fail or score rule, evidence type, source clause, and responsible
  reviewer.
- Generate a bidder response checklist split by envelope and separate bidder
  response data from evidence attachments.
- Create an evaluation matrix showing criterion, threshold/weight, bidder
  response, evidence/citation, reviewer result, missing/conflicting evidence,
  and approved score.
- Carry only awarded and approved records into contract, PO, SOV, change-order,
  progress, and invoice workflows. Preserve versions and approval history.
- Use the Azure Cosmos DB knowledge-graph baseline for traceability across
  requirements, submissions, evidence, award, contract, and invoices; use
  Cosmos keyword retrieval for passages. Validate the graph query model with a
  prototype before production; consider Azure AI Search only if it is available
  and evaluation shows the current retrieval path is insufficient.

## Reuse and source-rights notes

The September 2025 World Bank Works SPD states that it may be used and
reproduced for non-commercial purposes only and prohibits commercial use and
derivative works. For a commercial RFP builder, do not copy its form language or
turn it into a derivative template without permission. Use it as a research
reference, build original generic structures, and obtain qualified review of
applicable procurement forms and licensing. See the [official SPD](https://thedocs.worldbank.org/en/doc/fde19a98787493be6fc7abbc06508108-0290012025/original/SPD-RFB-Works-with-SEASH-disqualification-2Envelope-Sep-2025.docx).
