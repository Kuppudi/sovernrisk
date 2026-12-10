"""Verify invoice access through the actual shared App Service entry point."""

import pytest
from azure.core.exceptions import AzureError
from fastapi.testclient import TestClient

from backend.app.api import invoices
from backend.app.db.session import get_db
from backend.app.main import app
from backend.app.services.invoice_azure import InvoiceSettings


@pytest.fixture
def hosted(monkeypatch, db):
    monkeypatch.setenv("WEBSITE_INSTANCE_ID", "synthetic-app-service-instance")
    monkeypatch.setenv("WEBSITE_AUTH_ENABLED", "True")
    monkeypatch.setattr(invoices, "invoice_settings", lambda: InvoiceSettings(_env_file=None))

    class Store:
        def documents(self):
            return []

    monkeypatch.setattr(invoices, "configured", lambda: Store())
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
    return TestClient(app, base_url="https://shared.example", client=("10.0.0.1", 4321))


def test_app_service_requires_sign_in_before_invoice_storage(hosted, monkeypatch):
    def must_not_reach_storage():
        raise AssertionError("Anonymous requests must not access storage")

    monkeypatch.setattr(invoices, "configured", must_not_reach_storage)
    response = hosted.get("/api/invoices/documents")
    assert response.status_code == 401
    assert response.headers["Cache-Control"] == "no-store"
    assert hosted.get("/api/invoices/status").json()["mode"] == "azure"
    assert hosted.get("/api/models/status").status_code == 200


def test_signed_in_users_can_reach_shared_workspace(hosted):
    headers = {"X-MS-CLIENT-PRINCIPAL-ID": "synthetic-user", "Origin": "https://shared.example"}
    assert hosted.get("/api/invoices/documents", headers=headers).json() == []
    headers["Origin"] = "https://foreign.example"
    assert hosted.get("/api/invoices/documents", headers=headers).status_code == 403


def test_disabled_authentication_rejects_identity_headers(hosted, monkeypatch):
    monkeypatch.delenv("WEBSITE_AUTH_ENABLED", raising=False)
    assert hosted.get("/api/invoices/documents", headers={
        "X-MS-CLIENT-PRINCIPAL-ID": "synthetic-user",
    }).status_code == 401


def test_azure_https_termination_preserves_same_origin_uploads(hosted):
    internal = TestClient(app, base_url="http://shared.example", client=("10.0.0.1", 4321))
    headers = {"X-MS-CLIENT-PRINCIPAL-ID": "synthetic-user",
               "X-Forwarded-Proto": "https", "Origin": "https://shared.example"}
    assert internal.get("/api/invoices/documents", headers=headers).status_code == 200
    headers["Sec-Fetch-Site"] = "cross-site"
    assert internal.get("/api/invoices/documents", headers=headers).status_code == 403


def test_local_shared_server_rejects_remote_and_forged_hosts(hosted, monkeypatch):
    monkeypatch.delenv("WEBSITE_INSTANCE_ID")
    assert hosted.get("/api/invoices/documents").status_code == 403
    local = TestClient(app, base_url="http://127.0.0.1:8000", client=("127.0.0.1", 4321))
    assert local.get("/api/invoices/documents").status_code == 200
    assert local.get("/api/invoices/documents", headers={"Host": "foreign.example"}).status_code == 403


def test_shared_server_reports_provider_errors_without_secrets(hosted, monkeypatch):
    def unavailable():
        raise AzureError("synthetic-sensitive-provider-detail")

    monkeypatch.setattr(invoices, "configured", unavailable)
    response = hosted.get("/api/invoices/documents", headers={"X-MS-CLIENT-PRINCIPAL-ID": "synthetic-user"})
    assert response.status_code == 502
    assert "synthetic-sensitive" not in response.text
