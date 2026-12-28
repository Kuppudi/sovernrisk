# Construction RFP template library · Vietnam and India

Each project has two editable Word documents: an illustrative buyer-issued solicitation and a paired vendor response. The vendor response includes a project-specific example method and a requirements-response matrix. Replace placeholders with verified inputs. Edit copies rather than replacing these versioned originals.

These are **non-official demo templates**, not World Bank solicitations, active tenders, or submission-ready packages. The projects are real; the demo packages, requirements and sample vendor approaches are illustrative.

| Country | Demo construction package | Buyer RFP | Vendor response |
| --- | --- | --- | --- |
| VNM | Waterway channel and riverbank works | [Word](country-templates/VNM/vnm-p169954-buyer-rfp/v1/template.docx) | [Word](country-templates/VNM/vnm-p169954-vendor-response/v1/template.docx) |
| VNM | Wastewater collection and pumping works | [Word](country-templates/VNM/vnm-p173716-buyer-rfp/v1/template.docx) | [Word](country-templates/VNM/vnm-p173716-vendor-response/v1/template.docx) |
| VNM | Campus learning facility construction | [Word](country-templates/VNM/vnm-p166656-buyer-rfp/v1/template.docx) | [Word](country-templates/VNM/vnm-p166656-vendor-response/v1/template.docx) |
| VNM | Dam and spillway rehabilitation works | [Word](country-templates/VNM/vnm-p152309-buyer-rfp/v1/template.docx) | [Word](country-templates/VNM/vnm-p152309-vendor-response/v1/template.docx) |
| VNM | Transmission substation civil and electrical works | [Word](country-templates/VNM/vnm-p131558-buyer-rfp/v1/template.docx) | [Word](country-templates/VNM/vnm-p131558-vendor-response/v1/template.docx) |
| IND | Rural bridge and approach-road works | [Word](country-templates/IND/ind-p178581-buyer-rfp/v1/template.docx) | [Word](country-templates/IND/ind-p178581-vendor-response/v1/template.docx) |
| IND | Water supply network rehabilitation | [Word](country-templates/IND/ind-p174732-buyer-rfp/v1/template.docx) | [Word](country-templates/IND/ind-p174732-vendor-response/v1/template.docx) |
| IND | Distribution feeder and transformer site upgrades | [Word](country-templates/IND/ind-p170590-buyer-rfp/v1/template.docx) | [Word](country-templates/IND/ind-p170590-vendor-response/v1/template.docx) |
| IND | Urban stormwater drainage works | [Word](country-templates/IND/ind-p175728-buyer-rfp/v1/template.docx) | [Word](country-templates/IND/ind-p175728-vendor-response/v1/template.docx) |
| IND | Healthcare facility rehabilitation | [Word](country-templates/IND/ind-p179337-buyer-rfp/v1/template.docx) | [Word](country-templates/IND/ind-p179337-vendor-response/v1/template.docx) |

The [manifest](country-templates/manifest.json) records official project links, version IDs, pairings, local file hashes and proposed Blob paths. Project titles, countries, IDs and approval dates were checked against the public [World Bank project catalog API](https://search.worldbank.org/api/v2/projects?format=json). Project records establish context—not procurement requirements, packages, or vendor qualifications.

To regenerate, install [the local build dependency](template-build-requirements.txt) into the RFP virtual environment and run [the builder](build_country_templates.py). It defaults to the versioned artifact directory and accepts `--output` for a separate directory. It does not overwrite edited documents or publish anything. The RFP API and invoice app do not use this library yet.