"""Azure adapters for the shared and standalone Invoice Assistant."""

import base64
import hashlib
import json
import re
import time
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from azure.core.exceptions import AzureError, ResourceExistsError
from azure.cosmos import CosmosClient, exceptions
from azure.storage.blob import BlobServiceClient, ContentSettings
from fastapi import HTTPException
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]
if (ROOT.parent / "startup.sh").is_file():
    ROOT = ROOT.parent  # Source checkout; the release keeps backend/ at its root.
API_VERSION = "2024-11-30"
DOC_LIMIT = 200


class InvoiceSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    azure_document_intelligence_endpoint: str = ""
    azure_document_intelligence_api_key: SecretStr = SecretStr("")
    azure_openai_endpoint: str = ""
    azure_openai_api_key: SecretStr = SecretStr("")
    azure_openai_deployment: str = ""
    azure_storage_connection_string: SecretStr = SecretStr("")
    cosmos_endpoint: str = ""
    cosmos_key: SecretStr = SecretStr("")
    cosmos_database: str = ""
    blob_invoices_container: str = ""
    cosmos_invoices_container: str = ""
    invoice_workspace_id: str = ""

    def issues(self) -> list[str]:
        issues = []
        for key in type(self).model_fields:
            value = getattr(self, key)
            if isinstance(value, SecretStr):
                value = value.get_secret_value()
            if not value.strip():
                issues.append(f"Set {key.upper()}.")
            elif key.endswith("_endpoint"):
                try:
                    parsed = urlsplit(value)
                    if (parsed.scheme != "https" or not parsed.hostname or parsed.username
                            or parsed.password or parsed.query or parsed.fragment):
                        raise ValueError
                except ValueError:
                    issues.append(f"{key.upper()} must be an HTTPS endpoint without credentials or query parameters.")
        if self.invoice_workspace_id and not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", self.invoice_workspace_id):
            issues.append("INVOICE_WORKSPACE_ID must be 1–64 letters, digits, underscores or hyphens.")
        return issues


def provider_failure(name: str, error: Exception):
    status = getattr(error, "status_code", None)
    if isinstance(error, httpx.HTTPStatusError):
        status = error.response.status_code
    detail = f" (HTTP {status})" if isinstance(status, int) else ""
    raise HTTPException(502, f"{name} request failed{detail}. Check the endpoint, credentials, and network access.") from error


class AzureInvoiceStore:
    def __init__(self, settings: InvoiceSettings):
        self.tenant = settings.invoice_workspace_id
        self.blob = BlobServiceClient.from_connection_string(
            settings.azure_storage_connection_string.get_secret_value(), retry_total=1,
            connection_timeout=7, read_timeout=15,
        ).get_container_client(settings.blob_invoices_container)
        self.cosmos = CosmosClient(
            settings.cosmos_endpoint, credential=settings.cosmos_key.get_secret_value(),
            connection_timeout=7, read_timeout=15, retry_total=1, enable_endpoint_discovery=False,
        ).get_database_client(settings.cosmos_database).get_container_client(settings.cosmos_invoices_container)

    def check_blob(self) -> None:
        properties = self.blob.get_container_properties()
        if properties.get("public_access"):
            raise HTTPException(503, "The invoice Blob container must have private access.")

    def check_cosmos(self) -> None:
        properties = self.cosmos.read()
        if properties.get("partitionKey", {}).get("paths") != ["/tenant_id"]:
            raise HTTPException(503, "The invoice Cosmos container requires the /tenant_id partition key.")

    def key(self, source_id: str) -> str:
        return f"invoice-assistant/{self.tenant}/originals/{source_id}"

    def record(self, source_id: str) -> dict | None:
        try:
            item = self.cosmos.read_item(item=source_id, partition_key=self.tenant)
        except exceptions.CosmosResourceNotFoundError:
            return None
        return item if item.get("kind") == "invoice-document" else None

    def documents(self, reviewed: bool = False) -> list[dict]:
        where = " AND c.reviewed = true" if reviewed else ""
        return list(self.cosmos.query_items(
            query=f"SELECT TOP {DOC_LIMIT} * FROM c WHERE c.kind = @kind{where} ORDER BY c._ts DESC",
            parameters=[{"name": "@kind", "value": "invoice-document"}],
            partition_key=self.tenant,
        ))

    def save(self, source_id: str, contents: bytes, media: str, record: dict) -> dict:
        try:
            self.blob.upload_blob(
                self.key(source_id), contents, overwrite=False,
                content_settings=ContentSettings(content_type=media),
            )
        except ResourceExistsError:
            pass
        item = {**record, "id": source_id, "tenant_id": self.tenant, "kind": "invoice-document"}
        try:
            return self.cosmos.create_item(item)
        except exceptions.CosmosResourceExistsError:
            existing = self.record(source_id)
            if existing:
                return existing
            raise

    def download(self, source_id: str) -> bytes:
        return self.blob.download_blob(self.key(source_id)).readall()

    def review(self, source_id: str) -> dict:
        return self.cosmos.patch_item(
            item=source_id, partition_key=self.tenant,
            patch_operations=[{"op": "set", "path": "/reviewed", "value": True}],
        )


class AzureInvoiceModels:
    def __init__(self, settings: InvoiceSettings):
        self.settings = settings
        base = settings.azure_openai_endpoint.rstrip("/")
        self.chat_base = base if base.endswith("/openai/v1") else base + "/openai/v1"

    def analyze(self, contents: bytes, model: str = "prebuilt-invoice") -> dict:
        base = self.settings.azure_document_intelligence_endpoint.rstrip("/")
        headers = {"Ocp-Apim-Subscription-Key": self.settings.azure_document_intelligence_api_key.get_secret_value()}
        try:
            with httpx.Client(timeout=25, follow_redirects=False) as client:
                response = client.post(
                    f"{base}/documentintelligence/documentModels/{model}:analyze",
                    params={"api-version": API_VERSION},
                    headers=headers, json={"base64Source": base64.b64encode(contents).decode("ascii")},
                )
                response.raise_for_status()
                operation = response.headers["Operation-Location"]
                expected, actual = urlsplit(base), urlsplit(operation)
                if (expected.netloc.lower() != actual.netloc.lower() or actual.scheme != "https"
                        or actual.username or actual.password or not actual.path.startswith("/documentintelligence/")):
                    raise ValueError("Invalid provider polling URL")
                deadline = time.monotonic() + 100
                while time.monotonic() < deadline:
                    delay = response.headers.get("Retry-After", "2")
                    time.sleep(max(1, min(10, int(delay))) if delay.isdecimal() else 2)
                    response = client.get(operation, headers=headers)
                    if response.status_code == 429:
                        continue
                    response.raise_for_status()
                    body = response.json()
                    if body["status"] == "succeeded":
                        return body["analyzeResult"]
                    if body["status"] not in {"notStarted", "running"}:
                        raise ValueError("Document analysis failed")
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            provider_failure("Azure Document Intelligence", error)
        raise HTTPException(504, "Document analysis timed out. Try a smaller document or retry later.")

    def chat(self, prompt: str, payload: dict) -> dict:
        try:
            with httpx.Client(timeout=45, follow_redirects=False) as client:
                response = client.post(
                    f"{self.chat_base}/chat/completions",
                    headers={"api-key": self.settings.azure_openai_api_key.get_secret_value()},
                    json={
                        "model": self.settings.azure_openai_deployment,
                        "messages": [{"role": "system", "content": prompt},
                                     {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
                        "response_format": {"type": "json_object"},
                        "max_completion_tokens": 2200,
                    },
                )
                response.raise_for_status()
                result = json.loads(response.json()["choices"][0]["message"]["content"])
                if not isinstance(result, dict):
                    raise ValueError("Expected a JSON object")
                return result
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as error:
            provider_failure("Azure OpenAI", error)


@lru_cache
def invoice_settings() -> InvoiceSettings:
    return InvoiceSettings()


@lru_cache
def invoice_store() -> AzureInvoiceStore:
    try:
        store = AzureInvoiceStore(invoice_settings())
        store.check_blob()
        store.check_cosmos()
        return store
    except (AzureError, ValueError) as error:
        provider_failure("Azure Storage or Cosmos DB", error)


def source_id(contents: bytes) -> str:
    return hashlib.sha256(contents).hexdigest()
