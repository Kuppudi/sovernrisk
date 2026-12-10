INVOICE ASSISTANT · CENTRAL DOCUMENTATION
=========================================

Status date: 2026-12-08
Feature branch: feature/local-invoice-assistant

This folder is the central record for the local invoice assistant implementation,
testing, Azure OCR integration, next decisions and delivery history.

Contents
--------
- README.txt                  This index and current status.
- instructions.txt           Product, architecture, security and implementation plan.
- test-report.txt            Dated manual/native test results and commands.
- implementation-notes.txt   Code locations, decisions and unresolved issues.

Source data
-----------
All sample documents remain at:
  docs/sample-invoices/

Do not copy credentials, documents containing real invoice data, OCR keys or
private endpoints into this folder. The source workbook, PDFs, Word, HTML and text
files are demonstration data only.

Current implementation
----------------------
- Local format-native extraction script:
    app/backend/scripts/extract_invoices.py
- Local pytest coverage:
    app/backend/scripts/tests/test_invoice_extraction.py
- Azure Document Intelligence integration:
    Used with the prebuilt-invoice model for forced OCR testing.
- Credentials:
    Read only from the ignored local .env file.

Known verification state
------------------------
Native format testing:
- Excel workbook: 3/3 sheets passed.
- Word freight invoice: 1/1 passed.
- HTML contractor invoice: 1/1 passed.
- Azure Document Intelligence PDF smoke test: 1/1 passed.
- pytest: 2 tests passed.

Formats not yet treated as final implementation coverage:
- The three unstructured text files.
- Server/API integration.
- RAG retrieval.
- Drafting and approval workflow.
- Tenant and department isolation.
- Blob/Cosmos persistence.
- Uploaded document UI.

Azure network state
-------------------
The Azure AI Foundry/Cognitive Services resource is reachable after the laptop
public IP was added to the resource IP allowlist. Public IPs can change and
future local tests may require allowlist updates. Private/VNet access remains an
alternative for later hosted or secure testing.

Run local native and OCR tests:
  backend\.venv\Scripts\python.exe -m pytest -q app/backend/scripts/tests/test_invoice_extraction.py
  backend\.venv\Scripts\python.exe app\backend\scripts\extract_invoices.py --json
  backend\.venv\Scripts\python.exe app\backend\scripts\extract_invoices.py --file "docs/sample-invoices/pdf/01_office_equipment.pdf" --force-ocr --json

Operating rules
---------------
- Never print or commit credential values.
- Never aggregate USD, EUR and CAD into one total.
- Preserve source references and source format.
- Distinguish invoice total from balance due.
- Require human review for generated drafts.
- Keep sending/payment operations disabled until authentication and authorization exist.
