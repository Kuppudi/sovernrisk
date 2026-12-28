"""Read-only Azure configuration and connection checks for RFP Assist."""

import os
from dataclasses import dataclass
from pathlib import Path

from azure.cosmos import CosmosClient
from azure.storage.blob import BlobServiceClient
from dotenv import load_dotenv
import httpx


@dataclass(frozen=True)
class AzureStatus:
    enabled: bool
    configured: bool
    blob: dict
    cosmos: dict
    document_intelligence: dict
    openai: dict
    missing: tuple[str, ...]


class RfpAzureAdapter:
    def __init__(self) -> None:
        load_dotenv(dotenv_path=Path(__file__).resolve().parents[3] / ".env")
        self.enabled = os.getenv("RFP_AZURE_MODE", "").strip().lower() in {"1", "true", "yes"}

    def status(self) -> AzureStatus:
        names = (
            "AZURE_STORAGE_CONNECTION_STRING", "BLOB_RFP_CONTAINER",
            "COSMOS_ENDPOINT", "COSMOS_KEY", "COSMOS_RFP_DATABASE",
            "COSMOS_RFP_DOCUMENTS_CONTAINER", "COSMOS_RFP_RECORDS_CONTAINER",
            "AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT", "AZURE_DOCUMENT_INTELLIGENCE_API_KEY",
            "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_DEPLOYMENT", "AZURE_OPENAI_API_KEY",
        )
        missing = tuple(name for name in names if not os.getenv(name, "").strip())
        blob = {"configured": False, "verified": False}
        cosmos = {"configured": False, "verified": False}
        document_intelligence = {"configured": False, "verified": False}
        openai = {"configured": False, "verified": False}

        if self.enabled and not missing:
            connection = os.environ["AZURE_STORAGE_CONNECTION_STRING"]
            container_name = os.environ["BLOB_RFP_CONTAINER"]
            blob["configured"] = True
            try:
                blob_service = BlobServiceClient.from_connection_string(connection)
                properties = blob_service.get_container_client(container_name).get_container_properties()
                blob.update({"verified": True, "container": container_name, "etag": bool(properties.etag)})
            except Exception as error:
                blob["error"] = type(error).__name__

            cosmos["configured"] = True
            try:
                account = CosmosClient(os.environ["COSMOS_ENDPOINT"], credential=os.environ["COSMOS_KEY"])
                database = account.get_database_client(os.environ["COSMOS_RFP_DATABASE"])
                database.read()
                document_names = []
                for container_name in (
                    os.environ["COSMOS_RFP_DOCUMENTS_CONTAINER"],
                    os.environ["COSMOS_RFP_RECORDS_CONTAINER"],
                ):
                    database.get_container_client(container_name).read()
                    document_names.append(container_name)
                cosmos.update({
                    "verified": True,
                    "database": os.environ["COSMOS_RFP_DATABASE"],
                    "containers": document_names,
                })
            except Exception as error:
                cosmos["error"] = type(error).__name__

            di_endpoint = os.environ["AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT"].rstrip("/")
            document_intelligence["configured"] = True
            try:
                with httpx.Client(timeout=30) as client:
                    response = client.get(
                        di_endpoint + "/documentintelligence/documentModels/layout",
                        params={"api-version": "2024-11-30"},
                        headers={"Ocp-Apim-Subscription-Key": os.environ["AZURE_DOCUMENT_INTELLIGENCE_API_KEY"]},
                    )
                    document_intelligence.update({
                        "verified": response.status_code == 200,
                        "http_status": response.status_code,
                        "model": "layout",
                    })
            except Exception as error:
                document_intelligence["error"] = type(error).__name__

            openai["configured"] = True
            openai.update({
                "verified": False,
                "deployment": os.environ["AZURE_OPENAI_DEPLOYMENT"],
                "endpoint_configured": bool(os.environ["AZURE_OPENAI_ENDPOINT"]),
                "live_generation": False,
                "note": "Live generation is opt-in and must use fictional data.",
            })

        return AzureStatus(
            enabled=self.enabled,
            configured=not missing,
            blob=blob,
            cosmos=cosmos,
            document_intelligence=document_intelligence,
            openai=openai,
            missing=missing,
        )
