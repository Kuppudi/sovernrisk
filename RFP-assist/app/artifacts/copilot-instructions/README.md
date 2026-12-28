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

## Country construction template library

The [download index](COUNTRY_TEMPLATES.md) lists 20 editable buyer/vendor demo
documents across ten real World Bank project references. This library is local
and separate from the API fixture above.

## Template checker

Run the static DOCX, pairing, manifest-hash, project-ID/title/country/date/source-link,
disclaimer and placeholder checks with:

```powershell
RFP-assist\.venv\Scripts\python.exe RFP-assist\app\artifacts\copilot-instructions\check_country_templates.py
```

To also ask the existing Azure OpenAI deployment to flag potentially misleading
claims, add `--live`. This uses the shared `AZURE_OPENAI_*` values from the ignored
repository-root `.env` through the existing `FoundryChatModel`; it does not turn on
LLM draft filling. Only public project-catalog fields and the generated demo DOCX
text are sent. Reports are written beside the template manifest as
`checker-report.json` and `checker-report.md`. Findings are review aids, not proof;
all documents remain marked as drafts with missing fields listed.

The checker logic and contract tests are in `../backend/template_checker.py` and
`../backend/tests/test_template_checker.py`. The checker checks only the catalog
evidence available locally; it does not fetch full procurement plans, notices or
solicitation passages. Read [the checker/tool workflow](../../../TOOLS_AND_CHECKER_WORKFLOW.md)
before connecting specialist data tools or using the results beyond this demo.
