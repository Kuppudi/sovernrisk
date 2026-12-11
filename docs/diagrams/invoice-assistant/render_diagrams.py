"""Render implemented invoice flows; amber cards identify future work.
Run: python3 docs/diagrams/invoice-assistant/render_diagrams.py
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from drawing import Drawing, BLUE, GREEN, PURPLE, AMBER

OUT = Path(__file__).resolve().parent


def services():
    a = Drawing(OUT, "01-services", 1270, "Invoice Assistant | implemented services",
                "One workspace inside the shared VEGA app. Calls run through FastAPI; Azure resources are selected by server settings.")
    a.card(40, 185, 770, 145, "Knowledge chat", [
        "Upload files, open source evidence and mark sources reviewed",
        "Choose reviewed sources and ask questions with citations"], size=21)
    a.card(850, 185, 790, 145, "Generation chat", [
        "Describe an invoice; optionally use selected reviewed evidence",
        "Edit the draft, approve for this session, Print / Save PDF"], color=PURPLE, size=21)
    for x in (425,1245):
        a.line([(x,330),(x,395)])
    a.card(40, 395, 1600, 125, "FastAPI  /  /api/invoices/*  /  same App Service as VEGA", [
        "Hosted: App Service Authentication + principal header  |  Local: loopback only  |  Same-origin requests and no-store responses",
        "One configured INVOICE_WORKSPACE_ID for all permitted app users; Cosmos /tenant_id partition and Blob prefix use that value"], size=20)
    a.line([(840,520),(840,555)], arrow=False)
    a.line([(225,555),(1455,555)], arrow=False)
    for x in (225,635,1045,1455):
        a.line([(x,555),(x,605)])
    a.card(40, 605, 370, 195, "Blob Storage", [
        "Original file bytes", "Workspace + SHA-256 paths",
        "Private existing container", "Download/preview through API"], size=18)
    a.card(450, 605, 370, 195, "Cosmos DB for NoSQL", [
        "Text, fields, regions, metadata", "Review flag + workspace ID",
        "Reviewed keyword retrieval", "No vector policy required"], color=GREEN, size=18)
    a.card(860, 605, 370, 195, "Document Intelligence", [
        "PDF/images: prebuilt-invoice", "DOCX/XLSX: prebuilt-layout",
        "API polls until analysis ends", "TXT/CSV parsed locally"], size=18)
    a.card(1270, 605, 370, 195, "Azure OpenAI", [
        "Grounded Knowledge answers", "Provisional structured drafts",
        "JSON response + source refs", "No embeddings used"], color=PURPLE, size=18)
    a.card(40, 855, 770, 155, "Current execution and persistence", [
        "Upload request waits for analysis; no durable queue/worker",
        "Blob + Cosmos persist source documents and review status",
        "Chats, source collections, draft and approval live in React state"], color=GREEN, size=20)
    a.card(850, 855, 790, 155, "Planned production extensions", [
        "Durable jobs; vector search; persisted chats and draft revisions",
        "Version-bound approval, numbering and controlled PDF/DOCX exports",
        "Department/user document permissions beyond shared workspace"], color=AMBER, size=20)
    a.note(1070, "Cloud verification remains separate", "The code has Azure adapters. Live resource configuration, private network access, OCR/chat calls and hosted sign-in are not proven by diagrams.")
    a.save()


def frontend():
    a = Drawing(OUT, "02-frontend", 1250, "Invoice Assistant | workspace and state",
                "Desktop uses two chat spaces; small screens switch tabs. Both spaces use the same reviewed source collection.")
    a.card(40, 185, 1600, 100, "/invoices  /  shared React frontend", [
        "Configuration status -> /api/invoices/status  |  Azure mode loads the configured workspace; standalone static frontend can show samples"], size=19)
    a.card(40, 330, 770, 405, "1  Knowledge", [
        "Attach PDF, PNG/JPEG, DOCX, XLSX, UTF-8 TXT/CSV",
        "See upload results; open document and page evidence",
        "Review source -> POST /documents/{id}/review",
        "RAG setup selects reviewed source IDs in browser state",
        "Ask -> POST /knowledge/messages",
        "Open returned citations and source highlights",
        "No embedding build or indexing job is started"], size=20)
    a.card(850, 330, 790, 405, "2  Generation", [
        "Describe seller, buyer, due date, reference and line items",
        "Ask -> POST /generation/messages",
        "Pass the current draft and optional reviewed reference ID",
        "Edit structured fields and choose a company template",
        "Review missing fields before session approval",
        "Print / Save PDF uses the browser print dialog",
        "Drafts use USD; no sending or payment integration"], color=PURPLE, size=20)
    a.line([(425,735),(425,785),(1245,785),(1245,735)], color=GREEN)
    a.text(840, 760, "Use in generation: explicit reviewed source ID", size=19, anchor="middle", color=GREEN)
    a.section(830, "WHERE STATE LIVES TODAY")
    a.card(40, 875, 480, 165, "Azure persistence", [
        "Blob: original document bytes", "Cosmos: extracted text/fields/regions",
        "Cosmos: reviewed source flag"], color=GREEN, size=19)
    a.card(600, 875, 480, 165, "Browser / session", [
        "React: chats, collection, draft, approval", "Company templates: browser settings",
        "Refresh does not restore chat/draft state"], color=PURPLE, size=19)
    a.card(1160, 875, 480, 165, "Planned persistence", [
        "Saved collections and conversations", "Versioned drafts and durable approvals",
        "Server-generated export artifacts"], color=AMBER, size=19)
    a.note(1090, "Shared workspace authorization", "Hosted invoice users must sign in through App Service Authentication. All permitted users currently share the configured invoice workspace.")
    a.save()


def knowledge():
    a = Drawing(OUT, "03-knowledge-flow", 1580, "Invoice Knowledge | upload, review and retrieval",
                "Current implementation: synchronous request processing and keyword retrieval over reviewed Cosmos documents.")
    a.section(185, "A  /  UPLOAD AND EXTRACTION")
    a.card(40, 230, 480, 165, "1  Upload raw bytes", [
        "POST /api/invoices/documents?filename=...", "application/octet-stream; up to 20 MB",
        "Hash bytes and reuse an existing record"], size=19)
    a.card(600, 230, 480, 165, "2  Validate format and limits", [
        "PDF: unlocked; at most 50 pages", "Images: valid single-frame PNG/JPEG",
        "Office ZIP bounds; UTF-8 text limits"], size=19)
    a.card(1160, 230, 480, 165, "3  Analyze or decode", [
        "PDF/image -> DI prebuilt-invoice", "DOCX/XLSX -> DI prebuilt-layout",
        "TXT/CSV -> local text decoding"], size=19)
    for x in (520,1080):
        a.line([(x,312),(x+80,312)])
    a.line([(1400,395),(1400,440),(280,440),(280,485)])
    a.card(40, 485, 480, 185, "4  Save original + evidence", [
        "Blob: original bytes by workspace/hash", "Cosmos: normalized fields, text, regions",
        "Return source metadata to the UI", "Source starts unreviewed"], color=GREEN, size=19)
    a.card(600, 485, 480, 185, "5  Human source review", [
        "Inspect source fields and page preview", "Open the original when needed",
        "POST /documents/{id}/review", "Persist reviewed = true in Cosmos"], color=GREEN, size=19)
    a.card(1160, 485, 480, 185, "6  Choose retrieval scope", [
        "All reviewed sources or a collection", "Collection is a browser-held ID list",
        "Both chats share selected sourceIds", "No chunks, embeddings or index build"], color=PURPLE, size=19)
    for x in (520,1080):
        a.line([(x,577),(x+80,577)])
    a.section(720, "B  /  ASK A QUESTION")
    a.card(40, 765, 370, 205, "Question -> API", [
        "POST /knowledge/messages", "Question + optional sourceIds",
        "Resolve workspace from settings", "Missing matches -> explicit",
        "no-evidence response"], size=18)
    a.card(450, 765, 370, 205, "Read reviewed records", [
        "Cosmos partition: /tenant_id", "Up to 200 recent documents",
        "Filter collection IDs if supplied", "Keyword rank + number boost",
        "Retrieve up to four sources"], color=GREEN, size=18)
    a.card(860, 765, 370, 205, "Azure OpenAI chat", [
        "Reviewed text + field evidence", "Preserve currency distinctions",
        "Use only supplied S references", "Treat documents as data",
        "Return JSON text + sourceRefs"], color=PURPLE, size=18)
    a.card(1270, 765, 370, 205, "Answer + evidence", [
        "API validates source references", "UI shows returned source IDs",
        "Evidence view by page", "Original download via API",
        "Provider errors remain visible"], color=GREEN, size=18)
    for x in (410,820,1230):
        a.line([(x,867),(x+40,867)])
    a.card(40, 1025, 1600, 155, "Request lifecycle", [
        "The API waits for Document Intelligence and polls its operation URL before returning the uploaded source.",
        "Upload returns source metadata, not a durable 202 job contract. Reviewed records are immediately eligible for keyword retrieval.",
        "Source originals and metadata persist in Azure. The current collection selection and conversations remain in browser memory."], size=20)
    a.card(40, 1230, 1600, 155, "Planned production ingestion and indexing", [
        "Durable queue/worker, retries and recovery; malware scanning and richer conversion; source versions and audit events.",
        "Reviewed chunks + embedding deployment + Cosmos vector policies, with persisted collection/index revisions and access filters.",
        "These additions are not part of the current upload/retrieval path and do not follow merely from setting an embedding variable."], color=AMBER, size=20)
    a.note(1435, "Original files and generated drafts have different storage behavior", "The implemented Blob/Cosmos adapter stores uploaded sources. It does not persist chat transcripts, draft revisions or approved invoice exports.")
    a.save()


def generation():
    a = Drawing(OUT, "04-generation-flow", 1510, "Invoice Generation | implemented draft sequence",
                "Azure-backed structured drafting with browser-session editing, approval and print-to-PDF.")
    lanes = [(180,"User / reviewer",BLUE), (620,"React Generation UI",PURPLE),
             (1060,"FastAPI",BLUE), (1500,"Cosmos / OpenAI",GREEN)]
    for x,label,color in lanes:
        a.rect(x-140, 185, 280, 65, stroke=color)
        a.text(x, 206, label, size=21, bold=True, color=color, anchor="middle")
        a.line([(x,260),(x,1180)], arrow=False, dashed=True)

    def message(start,end,y,label,color=BLUE):
        x1,x2 = lanes[start][0],lanes[end][0]
        a.line([(x1,y),(x2,y)],color=color)
        a.text((x1+x2)/2,y-28,label,size=18,anchor="middle")

    message(0,1,320,"1  Describe or revise an invoice")
    message(1,2,400,"2  POST /generation/messages")
    message(2,3,480,"3  Retrieve selected reviewed evidence",GREEN)
    message(3,2,560,"Fields + text; up to four source records",GREEN)
    message(2,3,640,"4  Chat: request + evidence + current draft",PURPLE)
    message(3,2,720,"JSON: text, sourceRefs, provisional draft",PURPLE)
    message(2,1,800,"5  Validate schema and source refs")
    message(1,0,880,"6  Show editable draft and missing fields",PURPLE)
    message(0,1,960,"7  Confirm details; approve this session")
    a.card(380, 1010, 750, 95, "8  Browser print dialog  /  window.print()", [
        "Print / Save PDF uses the approved session preview"], color=PURPLE, size=19)
    a.line([(620,1105),(620,1150),(180,1150)],color=PURPLE)
    a.text(400, 1120, "Invoice document",size=18,anchor="middle",color=PURPLE)
    a.card(40, 1225, 770, 195, "Current behavior", [
        "Pinned handoff: reviewed reference ID is re-read in the workspace",
        "The model asks for missing values; drafts use USD",
        "Draft, conversation and approval remain in React session state",
        "An edit invalidates approval; company templates use browser settings"], color=GREEN, size=19)
    a.card(850, 1225, 790, 195, "Planned production behavior", [
        "Persisted draft revisions + approval identity and audit history",
        "Invoice numbering, concurrency checks and durable export jobs",
        "Server-rendered PDF/DOCX artifacts saved to Blob",
        "Sending and payment integrations are outside current implementation"], color=AMBER, size=19)
    a.save()


if __name__ == "__main__":
    services()
    frontend()
    knowledge()
    generation()
