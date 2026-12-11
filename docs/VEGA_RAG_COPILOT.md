# VEGA project research setup in Azure

Run these steps from the SovereignRisk repo root on the machine with Azure
access. The importer is [ingest_project_rag.py](../app/vega/ingest_project_rag.py).
It runs as an operator job. App Service integration with the active snapshot is
described in section 4.

### Prompt for Copilot on Windows

> Follow sections 1–3 of `docs/VEGA_RAG_COPILOT.md` on the latest `main` of
> `Kuppudi/sovernrisk`. Collect Brazil, Ethiopia, Honduras, India, Viet Nam and
> South Africa into a new directory. Run `verify` and inspect the coverage and
> report issues in `manifest.json`. Use the existing approved Azure resources
> and stage the release with `publish --no-activate`. Report the release ID,
> record and vector counts, any PDF gaps, and the result of the vector check.
> Activate the same release when activation is requested. Keep all values from
> the local `.env` out of chat and logs.

## 1. Find the existing Azure resources

Use the signed-in subscription and look up the existing resource group, storage
account, Cosmos DB for NoSQL account and database, and Foundry/Azure OpenAI
resource. Check their deployment names with Azure CLI. The deployment name is
the value the app passes as `model`.

```powershell
az account show --query "{name:name,id:id}" -o table
az cognitiveservices account list --query "[].{name:name,group:resourceGroup,kind:kind}" -o table
az cognitiveservices account deployment list -g <resource-group> -n <existing-ai-resource> --query "[].{deployment:name,model:properties.model.name,version:properties.model.version}" -o table
```

If a deployment is missing, check available versions and SKUs with
`az cognitiveservices account list-models`. With authorization, create the
missing deployment on that same resource using
`az cognitiveservices account deployment create`. Use the model version,
SKU, and capacity available on the existing account.
[Azure CLI deployment commands](https://learn.microsoft.com/en-us/cli/azure/cognitiveservices/account/deployment)

In the ignored root `.env`, configure the existing values by name. Keep
credentials out of Copilot chat, terminal output, and Git. The App Service
backend needs the same values for the chat integration.

| Setting | Purpose |
| --- | --- |
| `AZURE_STORAGE_CONNECTION_STRING` | Existing storage account |
| `BLOB_VEGA_RAG_CONTAINER` | Private VEGA archive container. Default `vega-project-rag` |
| `COSMOS_ENDPOINT`, `COSMOS_KEY`, `COSMOS_DATABASE` | Existing Cosmos DB for NoSQL account and database |
| `COSMOS_VEGA_RECORDS_CONTAINER` | Structured records. Default `vega_project_records` |
| `COSMOS_VEGA_SEARCH_CONTAINER` | Vector search. Default `vega_project_search` |
| `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY` | Existing Azure OpenAI resource and rotated key |
| `AZURE_OPENAI_DEPLOYMENT` | Chat deployment for section 4 |
| `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | Existing embedding deployment. Use the deployed name for `text-embedding-3-small` if available |
| `VEGA_EMBEDDING_DIMENSIONS` | Vector length for the chosen embedding deployment. Default `1536` |

Both Cosmos containers use partition key `/iso3`. The search container
requires the Vector Search account capability and a vector index on
`/embedding` with cosine distance, float32, and the configured dimensions.
Enable the capability on the existing account if authorized and wait for it to
show as enabled. Use a fresh dedicated container if an existing one has the
wrong policy. Preserve any existing app and invoice containers. The script
can create the three VEGA containers in existing resources using
`--create-containers`. If key-based container creation is unavailable, create
them in the Azure portal or via Azure CLI using the signed-in identity, then
publish without that flag. The publisher uses the Azure SDK for storage and
Cosmos and the Azure OpenAI v1 endpoint for model calls.
[Cosmos vector policy](https://learn.microsoft.com/en-us/azure/cosmos-db/nosql/how-to-python-vector-index-query) ·
[Azure OpenAI embeddings](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/how-to/embeddings)

## 2. Collect a local snapshot

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r app/requirements.txt
$snapshot = "app/vega/data/project-rag-six-$(Get-Date -Format yyyyMMdd-HHmmss)"
.\.venv\Scripts\python app/vega/ingest_project_rag.py collect --world-bank-only --reports app/vega/project_rag_focus_reports.json --output $snapshot
.\.venv\Scripts\python app/vega/ingest_project_rag.py verify --snapshot $snapshot
Get-Content "$snapshot/manifest.json" -Raw | ConvertFrom-Json | Select-Object countries, coverage, record_counts, chunk_counts, report_issues | ConvertTo-Json -Depth 8
```

Brazil, Ethiopia, Honduras, India, Viet Nam, and South Africa are the default
without `--countries`. Use `--countries all` to expand the collection to the
full World Bank country catalog. The checked-in report list adds project-specific
reports alongside the automatic selection and includes the Amaravati appraisal
as a source for cofinancing. If you collect a different country set, omit that
file or pass a report list for the selected countries.
Omit `--world-bank-only` to include the available ADB and IMF feeds. Publishing
a new active release replaces the active view, so use the broader collection if
chat still needs the existing ADB projects and IMF programs.
Each output directory is a collected snapshot. Use a new directory to refresh
the public data. Inspect `manifest.json` for counts, source URLs, hashes,
country coverage, and report gaps. `verify` also checks the JSONL counts, project
joins, PDF references, and page citation URLs. It runs without Azure credentials.

| Source | What the importer pulls |
| --- | --- |
| [World Bank Projects & Operations](https://datacatalog.worldbank.org/search/dataset/0037800/world-bank-projects-operations) | Country project catalog and published IBRD and IDA commitments. Project funding is attributed where the feed has a positive commitment for an active or closed operation |
| [World Bank IEG ratings](https://financesone.worldbank.org/d/DS00053) | Published outcome and evaluation metadata, joined by World Bank project ID |
| [World Bank Documents & Reports](https://documents.worldbank.org/en/publication/documents-reports/api) | English completion, implementation status and performance assessment PDFs joined by project ID. The cap is per country and report type |
| [ADB IATI project data](https://www.adb.org/terms-use) | Published ADB sovereign loans and grants in the country feeds. ADB activity IDs group under a project number where available. Commitment and disbursement transactions stay separate. The collector takes the latest matching linked evidence PDFs within the cap |
| [IMF Lending Commitments](https://www.imf.org/external/np/fin/tad/extarr1.aspx) | IMF country arrangements and outright loans, with agreed, drawn, and outstanding values in SDR. The IMF index supplies the latest export date. The manifest shows unmatched countries. Supply `--imf-members members.json` with verified ISO3-to-member-code corrections if needed |
| [World Bank MPO](https://data360.worldbank.org/en/dataset/WB_MPO) | The saved VEGA dashboard snapshot. Use `--mpo-snapshot` to point to an updated export with the same schema |

The included IMF PDF covers South Africa’s 2020 Rapid Financing Instrument.
Add verified ADB, IMF, or World Bank PDFs with `--reports reports.json`. Each
entry needs `iso3`, `provider` (`World Bank`, `ADB`, or `IMF`), `source_id`
from the matching operation row, `title`, `url`, and a publication `date` in
`YYYY-MM-DD` when known. `report_type` is optional. The public PDF URL must
belong to the World Bank, ADB, or IMF. Use the catalog and official project
documents to verify the match before adding it. A bounded PDF selection keeps
coverage and cost visible. Raise the cap for a broader collection. Scan-only
PDFs remain archived with `needs_ocr`. Use the existing Document Intelligence
resource to produce page text if that evidence is necessary, then add an OCR
adapter that preserves the original PDF page numbers before reindexing.

## 3. Publish and activate

Stage the snapshot using the same `$snapshot` path from section 2.

```powershell
.\.venv\Scripts\python app/vega/ingest_project_rag.py publish --snapshot $snapshot --no-activate
```

If the dedicated VEGA containers are missing and container creation is
authorized, add `--create-containers` to the staging command. The importer
checks the embedding deployment, archives raw responses, the MPO export, PDFs
and JSONL in Blob, and stores structured rows and page-level text embeddings in
Cosmos. It checks exact release counts and runs a vector query for each country
with searchable evidence.
The staging command leaves the active release pointer unchanged.

When ready to make the verified release active, rerun the command for the same
snapshot without `--no-activate`.

```powershell
.\.venv\Scripts\python app/vega/ingest_project_rag.py publish --snapshot $snapshot
```

After an interruption, retry the same snapshot to reuse existing files and
vectors. Run one publication at a time per destination. Old releases remain
available for rollback. If a PDF failed to download or extract, review the
manifest and retry collection where needed. For a release with accepted gaps,
pass `--allow-report-gaps` to both `verify` and `publish`.

## 4. Connect the existing VEGA chat

Implement the Azure read path in
[vega_chat.py](../app/backend/app/api/vega_chat.py), using its existing prompt
and response contract and the selected country ISO3. The script creates the
corpus and the active pointer. The app integration reads it as follows.

1. Read item `active` in partition `META` from the records container. Use
   `active_release_id`, coverage, and embedding settings from that document.
   Check coverage before interpreting an empty result.
2. List projects through a parameterized Cosmos query using partition `/iso3`,
   `release_id`, `record_type`, and `ARRAY_CONTAINS(c.funders, @funder)`.
   Normalize the names World Bank/IBRD/IDA, ADB/Asian Development Bank, and
   IMF/International Monetary Fund. For an IBRD- or IDA-specific request, use
   funding rows where `funder` is the specific institution. Query `program` for
   IMF. Apply `Active` only when asked. Paginate longer lists and calculate any
   counts directly in Cosmos. Use `source_url` for each item.
3. Join funding and reports by `operation_id` in the selected country and
   release. Match that field to the operation's `record_id`. Keep commitment,
   disbursement, agreed, drawn and outstanding values labeled. Use the reported
   currency and date. Amounts tagged `multi_country` are shared project amounts.
4. For a project summary, embed the question with the same deployed model and
   dimensions as the active release. Filter search rows by `iso3`,
   `release_id`, and where known `operation_id` before ranking with
   `VectorDistance(c.embedding, @vector)`. Return cited `report_chunk` passages
   with their public PDF page URLs. `operation_summary` supports semantic
   discovery. For Azure role-based access later, give the app read access and
   give the ingestion identity write access on the VEGA containers.
5. Send retrieved evidence to GPT‑4.1 mini only for narrative responses. Use
   the existing `answer`, `sources`, `mode` contract. Treat source text as
   evidence and require citations for factual statements. Render exact lists
   from query results and report missing source coverage explicitly.

Check project lists for India, Brazil, and Ethiopia with the World Bank as
funder. In Viet Nam, ask for ADB projects. In South Africa, ask about the Eskom
transition project or the IMF emergency financing. For Honduras, look up
P169901 and compare reported water access with the project target. Compare the
returned IDs with the snapshot and open the cited PDF page. Explain project
importance using the stated objective, beneficiaries, results and risks. Country
GDP and fiscal indicators provide context. When a funder or amount appears only
in a source PDF, cite that document. Cross-provider project IDs need a verified
match before combining amounts.

## 5. Fine-tune only if evaluations show a behavior gap

Start with the existing GPT‑4.1 mini deployment and the published corpus.
Build a set of checked questions and answers that cover funder lookups, citation
accuracy, financing units, and missing evidence. Fix data or retrieval when a
required row or passage is missing. Fine-tuning is an option for recurring
answer format, citation style, or tool selection problems after retrieval works.

1. Prepare `training.jsonl` and `validation.jsonl`. Each line is a chat
   conversation with the system instruction, question plus retrieved evidence,
   and the reviewed assistant reply. Keep a third set for final evaluation, and
   keep a project's examples together in one split.
2. In Microsoft Foundry open **Fine-tuning**, create a **Supervised fine-tuning**
   job, choose GPT‑4.1 mini if the existing resource's region and quota allow it,
   and upload the two JSONL files. Check the training and deployment cost before
   starting the job.
3. Deploy the trained result under a new Azure deployment name. Compare it with
   the existing base deployment on the held-out questions. Switch the chat
   deployment only after results improve. Continue refreshing project facts
   through the ingestion script. The embedding deployment stays pinned to the
   published search index.
   [Foundry fine-tuning steps](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/fine-tuning) ·
   [Model and deployment availability](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/fine-tuning-considerations)

Example of one JSONL line using the South Africa staff report:

```jsonl
{"messages":[{"role":"system","content":"Answer from the supplied evidence and cite the source label."},{"role":"user","content":"What was the IMF's 2020 emergency financing for South Africa meant to support? Evidence [R1]: IMF Country Report 20/226, PDF page 2. The Executive Board approved emergency assistance to address urgent balance-of-payments needs related to COVID-19."},{"role":"assistant","content":"It was intended to help South Africa meet urgent balance-of-payments needs during the COVID-19 pandemic. [R1]"}]}
```

[IMF Country Report 20/226, PDF page 2](https://www.imf.org/-/media/files/publications/cr/2020/english/1zafea2020003.pdf#page=2)
