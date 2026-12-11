"""Render all app and invoice diagrams: python3 docs/diagrams/render_diagrams.py."""

from pathlib import Path
import subprocess
import sys

from drawing import Drawing, BLUE, GREEN, PURPLE, AMBER

OUT = Path(__file__).resolve().parent


def app_overview():
    a = Drawing(OUT, "01-app-overview", 1190, "SovereignRisk AI | application overview",
                "VEGA and Invoice Assistant share one React build, one FastAPI process and one deployment ZIP.")
    a.card(40, 185, 770, 145, "VEGA  /  / and /simulator", [
        "Country map, relative debt pressure and learned peer groups",
        "Government debt history, World Bank outlook and research chat"], size=21)
    a.card(850, 185, 790, 145, "Invoice Assistant  /  /invoices", [
        "Knowledge: upload, inspect evidence, review and ask",
        "Generation: draft, edit, approve for this session and print"], color=PURPLE, size=21)
    for x in (425, 1245):
        a.line([(x, 330), (x, 395)])
    a.card(40, 395, 1600, 125, "One Linux Python App Service  /  sovernriskAI", [
        "React static files + FastAPI routes on the same origin  |  bash startup.sh  |  Port 8000 locally",
        "Hosted invoice data: App Service authentication + principal header; permitted users share one configured workspace"], size=20)
    a.line([(840, 520), (840, 555)], arrow=False)
    a.line([(280, 555), (1400, 555)], arrow=False)
    for x in (280, 840, 1400):
        a.line([(x, 555), (x, 600)])
    a.card(40, 600, 480, 165, "VEGA snapshot", [
        "/vega/risk.json -> map and debt chart",
        "Notebook export; no SQL query needed",
        "149 economies; 142 scored in this export"], size=19)
    a.card(600, 600, 480, 165, "Country Research Chat", [
        "POST /api/vega/countries/{iso3}/chat",
        "Snapshot + bundled/local report excerpts",
        "Optional Azure OpenAI cited answers"], color=GREEN, size=19)
    a.card(1160, 600, 480, 165, "Invoice API", [
        "/api/invoices/* -> Azure adapters",
        "Blob originals + Cosmos evidence records",
        "Document Intelligence + OpenAI chat"], color=PURPLE, size=19)
    a.section(810, "RELEASE AND OPTIONAL LEGACY PATHS")
    a.card(40, 855, 770, 155, "Build once, deploy explicitly", [
        "React build + FastAPI + reviewed VEGA export -> app-service.zip",
        "GitHub Actions: push builds; manual workflow deploys",
        "Notebooks and training run separately from App Service startup"], size=20)
    a.card(850, 855, 790, 155, "Legacy APIs remain in the server", [
        "WDI live reads use a five-minute memory cache",
        "Stored observations, reports and /health still use SQLAlchemy",
        "Scenario endpoints require separate trusted local model artifacts"], size=20)
    a.note(1050, "Verification boundary", "These diagrams describe repository code. Hosted deployment, sign-in, Azure connectivity and live OCR/chat need separate verification.")
    a.save()


def service_connections():
    a = Drawing(OUT, "02-service-connections", 1360, "SovereignRisk AI | services and connections",
                "Arrows show request or data flow. All Azure credentials and SDK calls remain on the backend.")
    for x, label in [(40, "FEATURE"), (450, "BACKEND / RETRIEVAL"), (860, "DATA / PROVIDER"), (1270, "RESULT")]:
        a.text(x, 180, label, size=18, bold=True)
    rows = [
        (230, "VEGA map + outlook", ["GET /vega/risk.json", "React reads the saved export"],
         "Static frontend delivery", ["Bundled JSON in frontend/dist", "No request-time model training"],
         "World Bank MPO export", ["Prepared by local notebooks", "History, estimate, projection"],
         "Country assessment", ["Relative score + peer group", "Published debt outlook"], BLUE),
        (440, "VEGA research chat", ["Question + selected country", "Optional previous question"],
         "Country-scoped keyword rank", ["Snapshot + available excerpts", "Up to three matching passages"],
         "Azure OpenAI  /  optional", ["Configured chat deployment", "Cited generation if available"],
         "Answer + source links", ["Generated or source summary", "Missing evidence is explicit"], GREEN),
        (650, "Invoice upload + review", ["PDF, image, Office, TXT/CSV", "Review after extraction"],
         "Validate + extract + persist", ["PDF/image: prebuilt-invoice", "DOCX/XLSX: prebuilt-layout"],
         "Azure DI + Blob + Cosmos", ["DI: OCR and layout analysis", "Originals + evidence records"],
         "Reviewed invoice source", ["Page preview + field regions", "Source content via API"], PURPLE),
        (860, "Invoice chats", ["Knowledge and Generation", "Collection + pinned source"],
         "Reviewed keyword retrieval", ["Invoice-number boost; top four", "Workspace partition is enforced"],
         "Cosmos + Azure OpenAI", ["Read reviewed invoice records", "Grounded JSON chat response"],
         "Citations + editable draft", ["UI validates draft fields", "Session approval + print/PDF"], PURPLE),
    ]
    for y, t1, l1, t2, l2, t3, l3, t4, l4, color in rows:
        for x, title, lines in [(40,t1,l1), (450,t2,l2), (860,t3,l3), (1270,t4,l4)]:
            a.card(x, y, 370, 155, title, lines, color=color, size=18)
        for x in (410, 820, 1230):
            a.line([(x,y+77), (x+40,y+77)], color=color)
    a.card(40, 1070, 770, 145, "Separate legacy services", [
        "World Bank WDI API -> in-memory cache -> /api/live/world-bank/*",
        "SQL + local PDFs -> BM25 -> optional OpenAI report answers"], size=20)
    a.card(850, 1070, 790, 145, "Planned extensions", [
        "Cosmos vector retrieval + embeddings; durable invoice jobs",
        "Full SQL-to-Blob/Cosmos migration; saved invoice revisions/exports"], color=AMBER, size=20)
    a.text(40, 1270, "Shared Azure OpenAI settings serve both features; resource names and deployment availability must be verified in the target environment.", size=19)
    a.save()


def ml_workflow():
    a = Drawing(OUT, "03-ml-workflow", 1580, "VEGA | data, scores and machine learning",
                "The displayed debt-pressure score, peer groups, World Bank outlook and experimental forecasts have different origins.")
    a.card(40, 185, 480, 155, "World Bank Data360  /  MPO", [
        "Edition-tagged economic observations",
        "Preserve units, reporting period and year",
        "Missing inputs stay visible"], size=19)
    a.card(600, 185, 480, 155, "wbg_data_gathering.ipynb", [
        "Collect and prepare country-year inputs",
        "Use one release for the assessment table",
        "Government debt / GDP + fiscal measures"], size=19)
    a.card(1160, 185, 480, 155, "wbg_risk_assessment.ipynb", [
        "Four inputs; split the work into branches",
        "Debt, interest/revenue, primary balance,",
        "and real GDP growth"], color=GREEN, size=19)
    for x in (520,1080):
        a.line([(x,262),(x+80,262)])
    a.line([(1400,340),(1400,385),(280,385)], arrow=False)
    for x in (280,840,1400):
        a.line([(x,385),(x,430)])
    a.card(40, 430, 480, 205, "A  /  Relative pressure score", [
        "Rank the latest complete country profiles",
        "Higher debt + interest -> more pressure",
        "Weaker balance + growth -> more pressure",
        "Equal mean of four ranks x 100",
        "Descriptive 0–100 score; not a probability"], size=18)
    a.card(600, 430, 480, 205, "B  /  Learned peer groups", [
        "Train K-means: three groups, four inputs",
        "Fit preprocessing on earlier rows only",
        "Current export: train years 2015–2020",
        "Assign later rows to learned centers",
        "Flag countries near two group centers"], color=GREEN, size=18)
    a.card(1160, 430, 480, 205, "C  /  Historical forecast test", [
        "Ridge learns next-year debt change",
        "Compare with and without peer groups",
        "Baseline: keep the earlier debt ratio",
        "Later-year tests use revised history",
        "Demonstration refit follows evaluation"], color=PURPLE, size=18)
    a.line([(280,635),(280,685)], arrow=False)
    a.line([(840,635),(840,685)], arrow=False)
    a.line([(280,685),(840,685)], arrow=False)
    a.line([(560,685),(560,735)])
    a.card(40, 735, 1040, 155, "Export  /  app/frontend/public/vega/risk.json", [
        "149 country profiles; 142 complete scores  |  2026 Annual Meetings release",
        "Score + peer groups + 2024/2025 history + 2026 estimate + 2027 World Bank projection",
        "The published World Bank outlook is the main debt chart; it is not the Ridge output"], size=20)
    a.line([(1400,635),(1400,735)], color=PURPLE)
    a.card(1160, 735, 480, 155, "Development evidence", [
        "2023–2025 test: 426 examples",
        "MAE: baseline 5.39; Ridge 5.57 pp",
        "Ridge + group: 5.61 percentage points"], color=PURPLE, size=19)
    a.section(935, "EARLIER / SEPARATE RESEARCH — NOT THE CURRENT MAP SCORE")
    a.card(40, 980, 770, 195, "Edition-based MPO forecast experiments", [
        "wbg_ground_truth / wbg_ml / wbg_boosting_comparison notebooks",
        "Targets are published next-year MPO forecasts, not actual outcomes",
        "Ridge and boosting compared against two simple debt baselines",
        "Keep these forecast-agreement results separate from revised-history tests"], size=19)
    a.card(850, 980, 790, 195, "Legacy default-onset + text experiments", [
        "WDI snapshots + BoC–BoE labels -> retrospective supervised learning",
        "Numerical models and a separate numerical + TF-IDF logistic model",
        "Artifacts, hashes, schema and snapshot must match for local scenarios",
        "Research estimates; production validation and calibration remain open"], color=PURPLE, size=19)
    a.card(40, 1220, 1600, 155, "Offline execution and Azure ML boundary", [
        "Current MPO notebooks use local CSVs and scikit-learn. App Service does not train a model when a user selects a country.",
        "Documented Azure ML workspace: sovernriskAI-diviml. Legacy command-job configuration exists; current hosted runs are unverified.",
        "Data lake, ML datastore bindings, model publication and hosted artifact readiness require their own checks."], color=AMBER, size=20)
    a.note(1420, "Evidence and models serve separate roles", "Retrieved report text supports a cited explanation. It does not train the MPO score, prove a forecast or supply verified causal model drivers.")
    a.save()


def rag_flows():
    a = Drawing(OUT, "04-rag-flows", 1530, "SovereignRisk AI | retrieval and grounded answers",
                "Three implemented retrieval paths use different stores and ranking logic. Vector retrieval is a future extension.")
    a.section(185, "A  /  CURRENT VEGA COUNTRY RESEARCH CHAT")
    a.card(40, 230, 480, 185, "Question + selected country", [
        "POST /api/vega/countries/{iso3}/chat",
        "Same risk.json figures as the map",
        "Bundled vega_evidence.json excerpts",
        "Optional local scenario evidence index"], size=19)
    a.card(600, 230, 480, 185, "Country + keyword retrieval", [
        "Filter ISO3 and availability by today",
        "Rank question and previous-query terms",
        "Up to three matching report passages",
        "Add the published MPO figures as R1"], color=GREEN, size=19)
    a.card(1160, 230, 480, 185, "Cited answer", [
        "Optional Azure OpenAI generation",
        "Otherwise a source-backed summary",
        "Report URL + PDF page where available",
        "Missing country evidence is disclosed"], color=GREEN, size=19)
    a.section(465, "B  /  CURRENT INVOICE KNOWLEDGE AND GENERATION")
    a.card(40, 510, 480, 185, "Uploaded invoice -> human review", [
        "Document Intelligence OCR/layout",
        "TXT/CSV decoded locally",
        "Blob originals; Cosmos text + regions",
        "Only reviewed records enter retrieval"], color=PURPLE, size=19)
    a.card(600, 510, 480, 185, "Workspace-scoped retrieval", [
        "Cosmos /tenant_id partition",
        "Optional sourceIds collection filter",
        "Keyword rank + invoice-number boost",
        "Top four; reviewed pinned source first"], color=PURPLE, size=19)
    a.card(1160, 510, 480, 185, "Grounded Azure OpenAI JSON", [
        "Reviewed text + field/page evidence",
        "Validate returned S1/S2 source refs",
        "Knowledge: answer and evidence links",
        "Generation: provisional structured draft"], color=PURPLE, size=19)
    a.section(745, "C  /  LEGACY COUNTRY DEBT-REPORT PIPELINE")
    a.card(40, 790, 480, 185, "Official World Bank reports", [
        "Discover + download official PDFs",
        "Native page text -> overlapping chunks",
        "Local PDF files + SQL report tables",
        "No integrated scanned-report OCR"], size=19)
    a.card(600, 790, 480, 185, "Country-scoped BM25", [
        "Processed reports; optional report IDs",
        "Read chunks through SQLAlchemy",
        "Return up to six page passages",
        "Separate from VEGA keyword rank"], color=GREEN, size=19)
    a.card(1160, 790, 480, 185, "Optional OpenAI report answer", [
        "Question + passages + economic context",
        "Keep research-model availability explicit",
        "Clickable report/page citations",
        "SQL and local report storage still needed"], color=GREEN, size=19)
    for y in (322,602,882):
        for x in (520,1080):
            a.line([(x,y),(x+80,y)])
    a.section(1025, "PLANNED  /  COSMOS VECTOR RETRIEVAL AND VEGA DSA EVIDENCE")
    a.card(40, 1070, 480, 185, "Evidence ingestion", [
        "Full DSA / MPO PDFs in private Blob",
        "Extract native text; OCR if needed",
        "Retain edition date and debt definition",
        "The DSA link register is not an index"], color=AMBER, size=19)
    a.card(600, 1070, 480, 185, "Embeddings + Cosmos vectors", [
        "Configure an embedding deployment",
        "Verify vector policies and dimensions",
        "Store chunks + metadata + vectors",
        "Apply country, date and access filters"], color=AMBER, size=19)
    a.card(1160, 1070, 480, 185, "Edition-aware explanations", [
        "Evidence known by the forecast edition",
        "Show later information separately",
        "Pass exact model + reference + baselines",
        "Return dated source/page citations"], color=AMBER, size=19)
    for x in (520,1080):
        a.line([(x,1162),(x+80,1162)], dashed=True, color=AMBER)
    a.note(1320, "No active embedding or vector index in these code paths", "Azure AI Search, a vector database and a new language-model training job are not prerequisites for the implemented keyword/BM25 retrieval.")
    a.text(40, 1460, "VEGA currently filters report availability by today's date; publication-edition filtering remains a gap for forecasting research.", size=19)
    a.save()


def resource_map():
    a = Drawing(OUT, "05-azure-resources", 1570, "SovereignRisk AI | Azure resource map",
                "Resource names come from the repository inventory. This is a code and documentation map, not a live Azure inventory.")
    a.section(185, "DOCUMENTED RESOURCE GROUP  /  wbg-poc-rg")
    a.card(40, 230, 770, 165, "Application host", [
        "App Service: sovernriskAI  |  Plan: ASP-wbgpocrg-afce",
        "One React + FastAPI release for VEGA and Invoice Assistant",
        "Microsoft Entra ID through App Service Authentication"], size=20)
    a.card(850, 230, 790, 165, "Service settings and private access", [
        "Keys / connection strings remain in server-side configuration",
        "Existing private endpoint + VNet + DNS path must be reachable",
        "Documented networks: wbgpoc-vnet and vnet-cfouxtit"], color=GREEN, size=20)
    a.line([(425,395),(425,440)], arrow=False)
    a.line([(280,440),(1400,440)], arrow=False)
    for x in (280,840,1400):
        a.line([(x,440),(x,485)])
    a.card(40, 485, 480, 195, "Blob  /  sovernriskaiv1", [
        "Documented app/model file account",
        "Invoice adapter: connection string",
        "BLOB_INVOICES_CONTAINER is configurable",
        "Originals under workspace/hash paths"], size=19)
    a.card(600, 485, 480, 195, "Cosmos DB  /  wbgpoc-cosmosdb", [
        "NoSQL application data account",
        "Invoice metadata/text/regions: implemented",
        "Existing container uses /tenant_id",
        "VEGA report vectors: planned"], color=GREEN, size=19)
    a.card(1160, 485, 480, 195, "Document Intelligence + OpenAI", [
        "Endpoint resource names: not established",
        "OCR/layout and chat adapters exist",
        "OpenAI chat settings shared by both apps",
        "Embedding deployment is not consumed"], color=PURPLE, size=19)
    a.section(725, "OFFLINE DATA, TRAINING AND SUPPORTING RESOURCES")
    a.card(40, 770, 480, 185, "ADLS Gen2  /  sovernriskai", [
        "Documented source-data lake",
        "Raw/versioned datasets and manifests",
        "Current MPO notebooks use local CSVs",
        "Storage/datastore bindings need checking"], color=AMBER, size=19)
    a.card(600, 770, 480, 185, "Azure ML  /  sovernriskAI-diviml", [
        "Documented primary ML workspace",
        "Other listed workspace: wbgpoc-azml",
        "Offline legacy training job config exists",
        "Current jobs/compute are unverified"], color=AMBER, size=19)
    a.card(1160, 770, 480, 185, "Operations + deployment", [
        "App Insights: sovernriskAI",
        "Key Vault: wbgpocrgsovdiv6922738757",
        "GitHub OIDC: sovernrisk-gh-oidc",
        "Connections/settings need live verification"], color=AMBER, size=19)
    a.card(40, 1000, 770, 185, "Legacy database boundary", [
        "PostgreSQL resource: sovernriskai-server",
        "Legacy stored-data/report routes and /health still use SQLAlchemy",
        "The selected target is Blob + Cosmos; full migration is unfinished",
        "VEGA snapshot and invoice storage do not query PostgreSQL"], size=20)
    a.card(850, 1000, 790, 185, "Listed resources with no proven runtime link", [
        "Data Factory: wbgpoc-df  |  no current runtime integration confirmed",
        "Foundry: wbgpoc-foundry  |  ownership/use not established for this app",
        "Do not infer a chat/OCR endpoint or running workflow from these names",
        "Queue/worker and vector policies remain proposed additions"], color=AMBER, size=19)
    a.card(40, 1230, 1600, 155, "Runtime settings select the actual invoice resources", [
        "Blob: AZURE_STORAGE_CONNECTION_STRING + BLOB_INVOICES_CONTAINER  |  Cosmos: COSMOS_ENDPOINT / KEY / DATABASE / INVOICES_CONTAINER",
        "Workspace: INVOICE_WORKSPACE_ID  |  OCR: AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT / API_KEY  |  Chat: AZURE_OPENAI_ENDPOINT / API_KEY / DEPLOYMENT",
        "Account names above are documented candidates. Resolve settings, resource ownership, private DNS and container schema before cloud use."], color=GREEN, size=18)
    a.note(1430, "Read the status labels as implementation evidence", "Adapters existing in code do not establish a deployed release, reachable private endpoint, configured model deployment or running Azure ML job.")
    a.save()


if __name__ == "__main__":
    app_overview()
    service_connections()
    ml_workflow()
    rag_flows()
    resource_map()
    subprocess.run([sys.executable, str(OUT / "invoice-assistant/render_diagrams.py")], check=True)
