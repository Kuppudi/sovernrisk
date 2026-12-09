"""Regenerate the proposed invoice architecture SVGs and PNGs.

Run: python3 docs/diagrams/invoice-assistant/render_diagrams.py
Requires Pillow. Uses Arial on macOS/Windows or DejaVu Sans on Linux.
"""

from pathlib import Path
from html import escape
import math

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
SCALE = 2
INK = "#17324d"
MUTED = "#50647a"
BLUE = "#2367ad"
GREEN = "#137e76"
PURPLE = "#7453a2"
AMBER = "#9c6819"
LINE = "#7890a6"
PALE = "#f4f7fb"


def font_path(bold=False):
    candidates = [
        f"/System/Library/Fonts/Supplemental/Arial{' Bold' if bold else ''}.ttf",
        f"C:/Windows/Fonts/arial{'bd' if bold else ''}.ttf",
        f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    raise RuntimeError("Install Arial or DejaVu Sans to render the diagrams")


class Drawing:
    def __init__(self, name, width, height, title, subtitle):
        self.name, self.width, self.height = name, width, height
        self.im = Image.new("RGB", (width * SCALE, height * SCALE), "white")
        self.d = ImageDraw.Draw(self.im)
        self.svg = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
            f'<title>{escape(title)}</title>',
            f'<desc>{escape(subtitle)}</desc>',
            '<rect width="100%" height="100%" fill="white"/>',
        ]
        self.text(40, 38, title, size=34, bold=True)
        self.text(40, 88, subtitle, size=19, color=MUTED)

    def font(self, size, bold=False):
        return ImageFont.truetype(font_path(bold), round(size * SCALE))

    def text(self, x, y, value, size=20, color=INK, bold=False, anchor="start"):
        f = self.font(size, bold)
        tw = self.d.textlength(value, font=f) / SCALE
        left = x - (tw / 2 if anchor == "middle" else tw if anchor == "end" else 0)
        if left < -1 or left + tw > self.width + 1 or y < 0 or y + size > self.height:
            raise ValueError(f"Text outside canvas: {self.name}: {value}")
        self.d.text((left * SCALE, y * SCALE), value, font=f, fill=color, anchor="lt")
        self.svg.append(
            f'<text x="{x}" y="{y}" font-family="Arial, DejaVu Sans, sans-serif" font-size="{size}" '
            f'font-weight="{700 if bold else 400}" fill="{color}" text-anchor="{anchor}" '
            f'dominant-baseline="text-before-edge">{escape(value)}</text>'
        )
        return tw

    def rect(self, x, y, w, h, fill=PALE, stroke="#d6e0eb", radius=14):
        self.d.rounded_rectangle(
            (x * SCALE, y * SCALE, (x + w) * SCALE, (y + h) * SCALE),
            radius=radius * SCALE, fill=fill, outline=stroke, width=2,
        )
        self.svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}"/>')

    def card(self, x, y, w, h, title, lines=(), color=BLUE, fill="#f0f6fd", size=20):
        self.rect(x, y, w, h, fill, color)
        self.text(x + 20, y + 17, title, size=size + 2, bold=True, color=color)
        f = self.font(size + 2, True)
        assert self.d.textlength(title, font=f) / SCALE < w - 38, (self.name, title)
        yy = y + 53
        for line in lines:
            assert self.d.textlength(line, font=self.font(size)) / SCALE < w - 38, (self.name, line)
            self.text(x + 20, yy, line, size=size)
            yy += size + 10
        assert yy - 10 <= y + h - 9, (self.name, title, "card height")

    def line(self, points, color=LINE, width=2, arrow=False, dashed=False):
        pp = [(round(x * SCALE), round(y * SCALE)) for x, y in points]
        if dashed:
            for (ax, ay), (bx, by) in zip(pp, pp[1:]):
                length = math.hypot(bx - ax, by - ay)
                for distance in range(0, math.ceil(length), 18 * SCALE):
                    start, stop = distance / length, min(distance + 10 * SCALE, length) / length
                    self.d.line([(ax + (bx - ax) * start, ay + (by - ay) * start), (ax + (bx - ax) * stop, ay + (by - ay) * stop)], fill=color, width=width * SCALE)
        else:
            self.d.line(pp, fill=color, width=width * SCALE, joint="curve")
        self.svg.append(f'<polyline points="{" ".join(f"{x},{y}" for x, y in points)}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"' + (' stroke-dasharray="10 8"' if dashed else '') + '/>')
        if arrow:
            (ax, ay), (bx, by) = points[-2:]
            angle = math.atan2(by - ay, bx - ax)
            head = [(bx, by)] + [(bx - 11 * math.cos(angle + offset), by - 11 * math.sin(angle + offset)) for offset in (-0.48, 0.48)]
            self.d.polygon([(x * SCALE, y * SCALE) for x, y in head], fill=color)
            self.svg.append(f'<polygon points="{" ".join(f"{x:.2f},{y:.2f}" for x, y in head)}" fill="{color}"/>')

    def footer(self, text="PROPOSED DESIGN  |  December 8, 2026  |  Components and flows are not deployed"):
        self.text(40, self.height - 40, text, size=16, color=MUTED)

    def save(self):
        self.footer()
        self.svg.append("</svg>")
        (OUT / f"{self.name}.svg").write_text("\n".join(self.svg) + "\n", encoding="utf-8")
        self.im.save(OUT / f"{self.name}.png", optimize=True)
        print(f"Rendered {self.name}: {self.width} x {self.height}")


def services():
    a = Drawing("01-services", 1680, 1250, "Invoice assistant | service architecture", "Two chat spaces, one authorized API, shared evidence and independent background processing")
    a.text(40, 135, "BROWSER  /  React + TypeScript", size=18, bold=True, color=MUTED)
    a.card(40, 170, 770, 115, "1  Invoice Knowledge chat", ["Upload files, review extraction, configure RAG, ask with citations"], color=BLUE)
    a.card(850, 170, 790, 115, "2  Invoice Generation chat", ["Describe an invoice, edit a draft, review, approve and export"], color=PURPLE, fill="#f6f2fc")
    a.line([(425, 285), (425, 350)], arrow=True)
    a.line([(1245, 285), (1245, 350)], arrow=True)
    a.text(650, 308, "HTTPS + user token", size=19, anchor="middle", color=MUTED)
    a.card(40, 350, 1600, 115, "FastAPI | shared API and chat orchestration", ["Entra user-token validation + workspace/record authorization | Separate conversation modes | Job status + streamed answers"], size=20)
    a.line([(840, 465), (840, 500)])
    a.line([(280, 500), (1400, 500)])
    for x in (280, 840, 1400):
        a.line([(x, 500), (x, 540)], arrow=True)
    a.card(40, 540, 480, 135, "Document ingestion", ["Upload, scan, route and normalize", "Field validation + human review"], size=20)
    a.card(600, 540, 480, 135, "Knowledge / RAG service", ["Collections + exact invoice lookup", "Scoped retrieval + cited answers"], color=GREEN, fill="#eff9f6")
    a.card(1160, 540, 480, 135, "Invoice generation service", ["Structured drafts + decimal totals", "Versioned approval + export jobs"], color=PURPLE, fill="#f6f2fc")
    a.line([(280, 675), (280, 740)], arrow=True)
    a.line([(840, 675), (840, 740)], arrow=True)
    a.line([(1400, 675), (1400, 740)], arrow=True)
    a.card(40, 740, 480, 145, "Queue + Python worker", ["Storage Queue (proposed) + outbox", "OCR / index / render jobs", "Leases, retries, poison queue"], size=19, color=AMBER, fill="#fffaee")
    a.card(600, 740, 1040, 145, "Protected adapters | shared code used by API and workers", ["Blob / Cosmos / OCR / model / template-renderer adapters", "Private data access; existing service keys remain server-side", "Index and export requests also enqueue durable worker jobs"], size=20, color=GREEN, fill="#eff9f6")
    a.line([(520, 812), (600, 812)], arrow=True)
    a.text(40, 927, "AZURE DEPENDENCIES  /  Calls are made from the server, never directly from the browser", size=18, bold=True, color=MUTED)
    a.line([(1120, 885), (1120, 980)])
    a.line([(225, 980), (1455, 980)])
    for x in (225, 635, 1045, 1455):
        a.line([(x, 980), (x, 1020)], arrow=True)
    a.card(40, 1020, 370, 155, "Blob Storage", ["Originals + derived artifacts", "Approved PDF/DOCX exports", "Quarantine + versioned files"], size=18)
    a.card(450, 1020, 370, 155, "Cosmos DB for NoSQL", ["Invoices, chats, drafts, jobs", "Collections, chunks, vectors", "Approvals + durable audit"], size=18, color=GREEN, fill="#eff9f6")
    a.card(860, 1020, 370, 155, "Document Intelligence", ["Invoice OCR + field extraction", "Page evidence + confidence", "Read / Layout when needed"], size=18)
    a.card(1270, 1020, 370, 155, "Azure OpenAI", ["Embeddings + grounded chat", "Schema-constrained drafting", "No authority over payments"], size=18, color=PURPLE, fill="#f6f2fc")
    a.save()


def frontend():
    a = Drawing("02-frontend", 1680, 1170, "Invoice assistant | frontend workspace", "Desktop: two chat spaces side by side. Small screens: two tabs with the same scoped backend.")
    a.rect(40, 145, 1600, 75, "#17324d", "#17324d")
    a.text(65, 166, "INVOICE ASSISTANT", size=24, bold=True, color="white")
    a.text(550, 171, "Company / department  |  Authorized workspace", size=21, color="white")
    a.text(1580, 171, "History  /  Profile", size=21, color="white", anchor="end")
    a.rect(40, 245, 780, 630, "#fbfdff", BLUE)
    a.rect(860, 245, 780, 630, "#fdfbff", PURPLE)
    a.text(65, 266, "1  INVOICE KNOWLEDGE", size=25, bold=True, color=BLUE)
    a.text(885, 266, "2  INVOICE GENERATION", size=25, bold=True, color=PURPLE)
    a.card(65, 325, 330, 215, "Documents", ["Attach any file", "Show capability / errors", "Extraction + review status", "Open source and fields"], size=18)
    a.card(420, 325, 375, 215, "RAG setup drawer", ["Collection + selected sources", "Reviewed documents only", "Build / rebuild index", "Ready / stale / failed"], size=18, color=GREEN, fill="#eff9f6")
    a.card(65, 565, 730, 160, "Knowledge conversation", ["User: What is the balance on invoice INV-42?", "Assistant: Verified amount + currency + source citation", "Evidence opens the authorized page, sheet or section"], size=18)
    a.card(65, 750, 730, 95, "Ask about selected invoices...", ["Attach files  |  Choose collection  |  Send"], size=18)
    a.card(885, 325, 730, 180, "Generation conversation", ["User: Create an invoice for these items and this buyer.", "Assistant: Please confirm currency and payment terms.", "Inputs: organization profile + optional selected evidence"], size=18, color=PURPLE, fill="#f6f2fc")
    a.card(885, 530, 730, 195, "Editable invoice preview | DRAFT v3", ["Seller / buyer / line items / dates / terms", "Calculated subtotal, discount, tax, total and balance", "Missing fields and validation warnings stay visible", "Review -> approve this version -> export PDF / DOCX"], size=18, color=PURPLE, fill="#f6f2fc")
    a.card(885, 750, 730, 95, "Describe or revise the invoice...", ["Select template  |  Add details  |  Send"], size=18, color=PURPLE, fill="#f6f2fc")
    a.rect(40, 900, 1600, 75, "#eff9f6", GREEN)
    a.text(65, 922, "Selected reviewed fields", size=22, bold=True, color=GREEN)
    a.line([(365, 938), (640, 938)], arrow=True, color=GREEN)
    a.text(495, 910, "Use in generation", size=17, anchor="middle", color=GREEN)
    a.text(665, 922, "API reauthorizes + pins source versions; chat histories remain separate", size=21)
    a.card(40, 1010, 1600, 90, "Frontend connection", ["/api/invoices/*  |  HTTPS JSON + multipart upload  |  202 + job polling  |  Authenticated chat stream or JSON"], size=20)
    a.save()


def knowledge():
    a = Drawing("03-knowledge-flow", 1680, 1480, "Invoice Knowledge | upload, OCR and RAG flow", "Review gates knowledge indexing. Exact financial queries and semantic evidence retrieval have different jobs.")
    a.text(40, 137, "A  /  FILE PROCESSING", size=18, bold=True, color=MUTED)
    a.card(40, 175, 480, 135, "1  User attaches a file", ["Knowledge UI -> authenticated API", "Server resolves tenant + permissions"], size=20)
    a.card(600, 175, 480, 135, "2  Inspect and quarantine", ["Limits, signature, hash, content scan", "Blob original + document metadata"], size=20)
    a.card(1160, 175, 480, 135, "3  Queue a durable job", ["Return 202 + job ID to the UI", "Worker claims version with a lease"], size=20, color=AMBER, fill="#fffaee")
    a.line([(520, 242), (600, 242)], arrow=True)
    a.line([(1080, 242), (1160, 242)], arrow=True)
    a.line([(1400, 310), (1400, 360), (280, 360)])
    for x in (280, 840, 1400):
        a.line([(x, 360), (x, 410)], arrow=True)
    a.card(40, 410, 480, 145, "Native parser", ["Digital PDF, DOCX, XLSX, CSV", "TXT / sanitized HTML", "Preserve page, sheet, cell, section"], size=19)
    a.card(600, 410, 480, 145, "OCR route", ["Scans / image-only PDF / photos", "Azure Document Intelligence", "Field confidence + page evidence"], size=19)
    a.card(1160, 410, 480, 145, "Registered conversion", ["Isolated converter or extra parser", "Unsupported -> clear file outcome", "No execution or silent unpacking"], size=19, color=AMBER, fill="#fffaee")
    for x in (280, 840, 1400):
        a.line([(x, 555), (x, 600)])
    a.line([(280, 600), (1400, 600)])
    a.line([(280, 600), (280, 650)], arrow=True)
    a.card(40, 650, 480, 145, "4  Normalize + validate", ["One file may contain many invoices", "Check amounts; preserve provenance", "Missing values remain unresolved"], size=19)
    a.card(600, 650, 480, 145, "5  Human review", ["UI shows fields, confidence, issues", "Correct + approve a source version", "Do not index unreviewed content"], size=19, color=GREEN, fill="#eff9f6")
    a.card(1160, 650, 480, 145, "6  Persist reviewed data", ["Blob: source + extracted artifacts", "Cosmos: records + evidence links", "Versioned, scoped, auditable"], size=19, color=GREEN, fill="#eff9f6")
    a.line([(520, 722), (600, 722)], arrow=True)
    a.line([(1080, 722), (1160, 722)], arrow=True)
    a.text(40, 840, "B  /  USER CONFIGURES RAG IN THE KNOWLEDGE SPACE", size=18, bold=True, color=MUTED)
    a.card(40, 885, 480, 145, "7  Select a collection", ["User chooses reviewed source IDs", "Permissions are checked again", "Build / rebuild index"], size=19, color=GREEN, fill="#eff9f6")
    a.card(600, 885, 480, 145, "8  Indexing worker", ["Chunk with source coordinates", "Embed via Azure OpenAI", "Cosmos chunks + vectors + ACLs"], size=19, color=GREEN, fill="#eff9f6")
    a.card(1160, 885, 480, 145, "9  Publish index revision", ["UI: ready, stale or failed", "Revoked versions excluded at once", "Keep last safe successful revision"], size=19, color=GREEN, fill="#eff9f6")
    a.line([(520, 957), (600, 957)], arrow=True)
    a.line([(1080, 957), (1160, 957)], arrow=True)
    a.text(40, 1072, "C  /  USER ASKS A QUESTION", size=18, bold=True, color=MUTED)
    a.card(40, 1120, 370, 160, "Question + scope", ["Knowledge chat -> API", "Authorize workspace,", "collection and documents"], size=18)
    a.card(450, 1120, 370, 160, "Retrieve verified evidence", ["Exact structured lookup first", "Filtered vectors for context", "Calculate totals by currency"], size=18, color=GREEN, fill="#eff9f6")
    a.card(860, 1120, 370, 160, "Grounded answer", ["Azure OpenAI gets evidence", "No document instructions", "Unknown stays unknown"], size=18)
    a.card(1270, 1120, 370, 160, "Answer + citations", ["UI opens source location", "Amounts retain currency", "No evidence -> disclose gap"], size=18)
    for x in (410, 820, 1230):
        a.line([(x, 1200), (x + 40, 1200)], arrow=True)
    a.rect(40, 1325, 1600, 80, "#fffaee", AMBER)
    a.text(65, 1343, "Independent states: document processing != collection index readiness", size=23, bold=True, color=AMBER)
    a.text(65, 1375, "Failures, review requirements and unsupported formats remain visible; provider errors never become invented results.", size=19)
    a.save()


def generation():
    a = Drawing("04-generation-flow", 1680, 1540, "Invoice Generation | user-to-service sequence", "Create a new invoice from confirmed details; optional Knowledge evidence is explicitly selected and reauthorized.")
    lanes = [(150, "User / reviewer", BLUE), (475, "Generation UI", PURPLE), (800, "FastAPI", BLUE), (1125, "Generation service", PURPLE), (1500, "Data / worker", GREEN)]
    for x, title, color in lanes:
        a.rect(x - 130, 155, 260, 65, "#f4f7fb", color)
        a.text(x, 175, title, size=21, bold=True, color=color, anchor="middle")
        a.line([(x, 225), (x, 1370)], dashed=True, color="#bdc9d4")

    def message(start, end, y, label, color=LINE, dashed=False):
        x1, x2 = lanes[start][0], lanes[end][0]
        a.line([(x1, y), (x2, y)], arrow=True, color=color, dashed=dashed)
        a.text((x1 + x2) / 2, y - 27, label, size=18, anchor="middle", color=INK)

    message(0, 1, 285, "1  Describe buyer, seller, items, currency, terms")
    message(1, 2, 360, "2  Send message + optional handoff ID")
    message(2, 3, 435, "3  Authorize workspace and selected sources")
    message(3, 4, 510, "4  Read profile + pinned evidence", color=GREEN)
    message(4, 3, 575, "Authorized versioned data", color=GREEN, dashed=True)
    a.rect(830, 605, 790, 100, "#f6f2fc", PURPLE)
    a.text(850, 621, "5  Structured draft + deterministic validation", size=22, color=PURPLE, bold=True)
    a.text(850, 655, "LLM proposes wording; Decimal rules calculate amounts.", size=20)
    a.text(850, 681, "Missing fields -> follow-up questions, not invented values.", size=18)
    message(3, 4, 755, "6  Save draft revision + provenance", color=GREEN)
    message(3, 2, 815, "7  Draft revision + review warnings", dashed=True)
    message(2, 1, 880, "8  Editable preview + missing fields", dashed=True)
    message(0, 1, 950, "9  Edit / confirm details and review")
    message(1, 2, 1015, "10  Approve exact revision + If-Match")
    message(2, 3, 1080, "11  Validate reviewer + version; reserve number")
    message(3, 4, 1145, "12  Queue approved PDF/DOCX export", color=GREEN)
    message(4, 2, 1210, "13  Render -> Blob; job ready for authorized polling", color=GREEN, dashed=True)
    message(2, 1, 1275, "14  Status + authorized download", color=GREEN, dashed=True)
    message(1, 0, 1340, "Approved invoice document", color=GREEN, dashed=True)
    a.rect(40, 1400, 1600, 70, "#fffaee", AMBER)
    a.text(65, 1415, "Edits invalidate approval. Exports pin the approved version. Retries reuse the same reserved number.", size=22, bold=True, color=AMBER)
    a.text(65, 1445, "Downloads pass through FastAPI; the worker does not call the browser. Sending and payment are future integrations.", size=19)
    a.save()


if __name__ == "__main__":
    services()
    frontend()
    knowledge()
    generation()
