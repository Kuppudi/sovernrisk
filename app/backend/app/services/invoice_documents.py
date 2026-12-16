"""Validation and source coordinates for uploaded invoices."""

import math
from io import BytesIO
from pathlib import Path
from threading import Lock
from zipfile import BadZipFile, ZipFile

import pypdfium2
from fastapi import HTTPException
from PIL import Image, ImageOps
from pypdf import PdfReader
from pypdf.errors import PdfReadError

MAX_UPLOAD = 20 * 1024 * 1024
MAX_PAGES = 50
MAX_TEXT = 120_000
PDF_RENDER_LOCK = Lock()

FIELD_TYPES = {
    "VendorName": ("company", "Seller"),
    "CustomerName": ("company", "Buyer"),
    "InvoiceId": ("detail", "Invoice number"),
    "InvoiceDate": ("detail", "Invoice date"),
    "DueDate": ("detail", "Due date"),
    "PurchaseOrder": ("detail", "Purchase order"),
    "SubTotal": ("amount", "Subtotal"),
    "TotalTax": ("amount", "Tax"),
    "InvoiceTotal": ("amount", "Invoice total"),
    "AmountDue": ("amount", "Balance due"),
    "Description": ("item", "Line item"),
    "Quantity": ("item", "Quantity"),
    "UnitPrice": ("amount", "Unit price"),
    "Amount": ("amount", "Line amount"),
}


def invoice_input(name: str, content: bytes) -> tuple[str, str, str | None, bytes]:
    """Return format, download MIME, OCR model and the bytes it should receive."""
    suffix = Path(name).suffix.lower()
    if suffix == ".pdf" and content.startswith(b"%PDF-"):
        try:
            pdf = PdfReader(BytesIO(content))
            if pdf.is_encrypted or not (1 <= len(pdf.pages) <= MAX_PAGES):
                raise HTTPException(422, f"Use an unlocked PDF with up to {MAX_PAGES} pages.")
        except (PdfReadError, ValueError, OSError, RuntimeError) as error:
            raise HTTPException(422, "This PDF cannot be read.") from error
        return "pdf", "application/pdf", "prebuilt-invoice", content
    if suffix in {".jpg", ".jpeg", ".png"}:
        mime = "image/png" if suffix == ".png" else "image/jpeg"
        return "image", mime, "prebuilt-invoice", image_preview(content, mime)
    if suffix in {".docx", ".xlsx"}:
        kind, marker = ("word", "word/document.xml") if suffix == ".docx" else ("spreadsheet", "xl/workbook.xml")
        try:
            with ZipFile(BytesIO(content)) as archive:
                members = archive.infolist()
                if (len(members) > 4000 or marker not in archive.namelist()
                        or sum(member.file_size for member in members) > 80 * 1024 * 1024
                        or any(member.flag_bits & 1 for member in members)):
                    raise ValueError("Unsupported Office package")
        except (BadZipFile, ValueError) as error:
            raise HTTPException(422, "This Office document is unreadable, encrypted or too large.") from error
        return kind, "application/octet-stream", "prebuilt-layout", content
    if suffix in {".txt", ".csv"} and len(content) <= MAX_TEXT:
        try:
            if "\x00" in content.decode("utf-8-sig"):
                raise ValueError
        except ValueError as error:
            raise HTTPException(422, "Save this text or CSV file in UTF-8 encoding.") from error
        return "text", "text/plain", None, content
    raise HTTPException(415, "Upload a PDF, PNG, JPEG, DOCX, XLSX, or a UTF-8 TXT/CSV up to 120 KB.")


def image_preview(content: bytes, mime: str) -> bytes:
    try:
        with Image.open(BytesIO(content)) as image:
            expected = {"image/png": "PNG", "image/jpeg": "JPEG"}[mime]
            if image.format != expected or image.width * image.height > 16_000_000 or getattr(image, "is_animated", False):
                raise ValueError
            image = ImageOps.exif_transpose(image).convert("RGB")
            result = BytesIO()
            image.save(result, format="PNG")
            return result.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise HTTPException(422, "Use a valid single-frame PNG or JPEG under 16 megapixels.") from error


def render_pdf(content: bytes, page_number: int) -> bytes:
    try:
        with PDF_RENDER_LOCK, pypdfium2.PdfDocument(content) as document:
            if not 1 <= page_number <= len(document):
                raise HTTPException(404, "Page not found.")
            page = document[page_number - 1]
            try:
                width, height = page.get_size()
                bitmap = page.render(scale=min(2, 1600 / max(width, height)))
                try:
                    result = BytesIO()
                    bitmap.to_pil().save(result, format="PNG")
                    return result.getvalue()
                finally:
                    bitmap.close()
            finally:
                page.close()
    except (OSError, ValueError, pypdfium2.PdfiumError) as error:
        raise HTTPException(422, "This page could not be previewed. Open the original PDF instead.") from error


def _visible_box(region: dict, dimensions: dict) -> dict:
    polygon = region.get("polygon") or []
    if not polygon or len(polygon) % 2 or not dimensions:
        return {}
    width, height = dimensions["width"], dimensions["height"]
    xs, ys = polygon[::2], polygon[1::2]
    if not all(isinstance(n, (int, float)) and math.isfinite(n) for n in polygon):
        return {}
    left, top = max(0, min(xs) / width), max(0, min(ys) / height)
    right, bottom = min(1, max(xs) / width), min(1, max(ys) / height)
    if right <= left or bottom <= top:
        return {}
    return {"x": left, "y": top, "width": right - left, "height": bottom - top}


def invoice_record(filename: str, kind: str, mime: str, result: dict) -> dict:
    pages = {page["pageNumber"]: page for page in result.get("pages", [])[:MAX_PAGES]}
    dimensions = {number: page for number, page in pages.items() if page.get("width", 0) > 0 and page.get("height", 0) > 0}
    regions = []
    invoice_numbers = []
    currencies = set()
    for document in result.get("documents", [])[:20]:
        fields = document.get("fields") or {}
        number = (fields.get("InvoiceId") or {}).get("valueString")
        if number:
            invoice_numbers.append(number[:100])
        for key in ("InvoiceTotal", "AmountDue"):
            currency = (fields.get(key) or {}).get("valueCurrency", {}).get("currencyCode")
            if currency:
                currencies.add(currency)
        items = (fields.get("Items") or {}).get("valueArray") or []
        field_sets = [fields] + [item.get("valueObject") or {} for item in items[:80]]
        for field_set in field_sets:
            for name, field in field_set.items():
                if name not in FIELD_TYPES or not field.get("content"):
                    continue
                category, label = FIELD_TYPES[name]
                bounds = field.get("boundingRegions") or [{}]
                confidence = field.get("confidence")
                confidence_data = ({"confidence": confidence}
                                   if isinstance(confidence, (int, float)) and not isinstance(confidence, bool)
                                   and math.isfinite(confidence) and 0 <= confidence <= 1 else {})
                for box in bounds[:4]:
                    page = box.get("pageNumber", 1)
                    regions.append({"category": category, "label": label, "value": field["content"][:320],
                                    "page": page, **confidence_data, **_visible_box(box, dimensions.get(page, {}))})
    return {
        "fileName": filename, "format": kind, "mime": mime, "reviewed": False,
        "invoiceNumber": ", ".join(dict.fromkeys(invoice_numbers))[:200],
        "currency": ", ".join(sorted(currencies)), "pageCount": len(pages) or 1,
        "regions": regions[:350], "text": str(result.get("content") or "")[:MAX_TEXT],
    }
