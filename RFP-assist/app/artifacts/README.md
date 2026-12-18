# Artifacts

`fictional-works-package.json` contains the Northbank solicitation, source
locations, supported questions, and two fictional submissions. The fixture uses
original text. Use synthetic data for future commits here.

[Intent routing](intent-routing.md) defines the five chatbot routes, the
clarification loop, and the final response step. Use it as the reference when
adding or reviewing routes.

## Sample construction RFPs

These fictional Word documents include a scope, procurement timetable, separate
technical and financial response instructions, evaluation criteria, an editable
pricing schedule, and invoice requirements.

| Sample | Pricing and billing model |
| --- | --- |
| [Northbank Road and Drainage Works](sample-rfps/northbank-road-and-drainage.docx) | Unit prices billed against measured and accepted quantities. |
| [Alder Civic Center Renovation](sample-rfps/alder-civic-center-renovation.docx) | Lump sum billed by progress against a schedule of values. |
| [Harborpoint Standby Power Upgrade](sample-rfps/harborpoint-electrical-upgrade.docx) | Fixed price billed at accepted milestones. |

The Northbank Word sample uses the same fictional setting as the local demo.
Its reference, RFP-NC-01, identifies a separate sample from the demo's RFB-NC-01.

[Template graph fixture](sample-rfps/template-graph.json) links the fictional
Word examples to local country and category test cases. Vietnam (`VNM`) is
the pilot lookup. Every mapping in this fixture is for demo use.
