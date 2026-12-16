from pathlib import Path
import json

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.app import invoice_local
from backend.app.main import app as shared_app
from backend.app.api import invoices as local
from backend.app.services import invoice_azure as azure
from backend.app.services.invoice_azure import InvoiceSettings
from backend.app.services.invoice_documents import invoice_record


class FakeStore:
    def __init__(self):
        self.records = {}
        self.files = {}

    def record(self, key):
        return self.records.get(key)

    def documents(self, reviewed=False):
        return [item for item in self.records.values() if item["reviewed"] or not reviewed]

    def save(self, key, contents, mime, item):
        self.files[key] = contents
        self.records[key] = {"id": key, **item}
        return self.records[key]

    def download(self, key):
        return self.files[key]

    def review(self, key):
        self.records[key]["reviewed"] = True
        return self.records[key]


class FakeModels:
    calls = []

    def __init__(self, _configuration):
        pass

    def analyze(self, contents, model):
        assert contents.startswith(b"%PDF") and model == "prebuilt-invoice"
        return {
            "content": "BPC-EXP-2026-209 Atlas Manufacturing Invoice total 3,420.20 EUR",
            "pages": [{"pageNumber": 1, "width": 10, "height": 10}],
            "documents": [{"fields": {"InvoiceId": {
                "content": "BPC-EXP-2026-209", "valueString": "BPC-EXP-2026-209",
                "confidence": 0.931,
                "boundingRegions": [{"pageNumber": 1, "polygon": [1, 2, 3, 2, 3, 4, 1, 4]}],
            }}}],
        }

    def chat(self, prompt, payload):
        self.calls.append((prompt, payload))
        assert payload["evidence"][0]["invoiceNumber"] == "BPC-EXP-2026-209"
        response = {"text": "I found invoice BPC-EXP-2026-209 [S1].", "sourceRefs": ["S1"]}
        if prompt == local.GENERATION:
            response["draft"] = {"buyer": "Atlas Manufacturing", "items": [
                {"description": "Sealed ball bearings", "quantity": "2", "unitPrice": "18.50"},
            ]}
        return response


@pytest.fixture(params=["standalone", "shared"])
def client(monkeypatch, request):
    monkeypatch.delenv("WEBSITE_INSTANCE_ID", raising=False)
    store = FakeStore()
    monkeypatch.setattr(local, "configured", lambda: store)
    monkeypatch.setattr(local, "AzureInvoiceModels", FakeModels)
    FakeModels.calls.clear()
    app = invoice_local.app if request.param == "standalone" else shared_app
    return TestClient(app, base_url="http://127.0.0.1:8000", client=("127.0.0.1", 54321))


def test_upload_review_and_both_chats_share_pinned_evidence(client):
    document = Path("docs/sample-invoices/pdf/03_international_goods.pdf").read_bytes()
    uploads = "/api/invoices/documents"
    response = client.post(f"{uploads}?filename=goods.pdf", content=document,
                           headers={"Content-Type": "application/octet-stream"})
    assert response.status_code == 200
    identity = response.json()["id"]
    assert response.json()["reviewed"] is False
    assert client.get(uploads).json()[0]["id"] == identity
    assert client.get(f"{uploads}/{identity}/content").content == document
    assert client.get(f"{uploads}/{identity}/preview/1").content.startswith(b"\x89PNG")
    evidence = client.get(f"{uploads}/{identity}/evidence").json()
    assert evidence["regions"][0]["x"] == 0.1
    assert evidence["regions"][0]["category"] == "detail"
    assert evidence["regions"][0]["confidence"] == 0.931
    query = {"message": "What is the total on BPC-EXP-2026-209?", "sourceIds": [identity]}
    knowledge = "/api/invoices/knowledge/messages"
    assert client.post(knowledge, json=query).json()["sourceIds"] == []
    assert not FakeModels.calls
    assert client.post(f"{uploads}/{identity}/review").json()["reviewed"]
    assert client.post(knowledge, json=query).json()["sourceIds"] == [identity]
    assert client.post(knowledge, json={**query, "sourceIds": []}).json()["sourceIds"] == []
    reply = client.post("/api/invoices/generation/messages", json={
        "message": "Use the line items from the selected invoice", "sourceIds": [], "referenceId": identity,
    })
    assert reply.status_code == 200
    assert reply.json()["draft"]["items"][0]["unitPrice"] == "18.50"
    assert reply.json()["sourceIds"] == [identity]


@pytest.mark.parametrize("confidence, expected", [(0, 0), (1, 1), (None, None), (-0.1, None), (1.1, None), (True, None), (float('nan'), None)])
def test_invoice_record_preserves_only_valid_field_confidence(confidence, expected):
    result = {"documents": [{"fields": {"InvoiceId": {"content": "INV-1", "confidence": confidence}}}]}
    region = invoice_record("invoice.pdf", "pdf", "application/pdf", result)["regions"][0]
    assert region.get("confidence") == expected
    if expected is None:
        assert "confidence" not in region


def test_rejects_cross_site_and_reports_only_setting_names(client, monkeypatch):
    monkeypatch.delenv("AZURE_STORAGE_CONNECTION_STRING", raising=False)
    monkeypatch.setattr(local, "invoice_settings", lambda: InvoiceSettings(_env_file=None))
    status = client.get("/api/invoices/status").json()
    assert status["mode"] == "azure" and status["ready"] is False
    assert "Set AZURE_STORAGE_CONNECTION_STRING." in status["issues"]
    denied = client.post("/api/invoices/knowledge/messages", json={"message": "Get my invoice"},
                         headers={"Origin": "https://other.example"})
    assert denied.status_code == 403
    rejected = client.post("/api/invoices/documents?filename=wrong.pdf", content=b"not a PDF",
                           headers={"Content-Type": "application/octet-stream"})
    assert rejected.status_code == 415


def test_azure_adapter_uses_key_headers_and_rejects_foreign_ocr_poll(monkeypatch):
    config = InvoiceSettings(
        _env_file=None,
        azure_document_intelligence_endpoint="https://ocr.example",
        azure_document_intelligence_api_key="test-ocr-key",
        azure_openai_endpoint="https://chat.example/openai/v1",
        azure_openai_api_key="test-chat-key",
        azure_openai_deployment="test-deployment",
    )
    original = httpx.Client
    seen = []

    def respond(request):
        seen.append(str(request.url))
        if request.url.host == "chat.example":
            assert request.headers["api-key"] == "test-chat-key"
            assert json.loads(request.content)["model"] == "test-deployment"
            return httpx.Response(200, json={"choices": [{"message": {
                "content": '{"text":"done","sourceRefs":[]}',
            }}]})
        assert request.headers["Ocp-Apim-Subscription-Key"] == "test-ocr-key"
        if request.method == "POST":
            assert request.url.params["api-version"] == "2024-11-30"
            operation = "https://ocr.example/documentintelligence/operation" if len(seen) == 1 else "https://foreign.example/operation"
            return httpx.Response(202, headers={"Operation-Location": operation})
        return httpx.Response(200, json={"status": "succeeded", "analyzeResult": {"content": "invoice"}})

    monkeypatch.setattr(azure.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(azure.httpx, "Client", lambda **options: original(transport=httpx.MockTransport(respond), **options))
    client = azure.AzureInvoiceModels(config)
    assert client.analyze(b"invoice")["content"] == "invoice"
    assert client.chat("reply in JSON", {})["text"] == "done"
    with pytest.raises(HTTPException, match="Azure Document Intelligence") as error:
        client.analyze(b"invoice")
    assert error.value.status_code == 502
    assert len(seen) == 4 and not any("foreign.example" in url for url in seen)
