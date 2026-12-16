"""Read VEGA project/reports snapshots from Cosmos for chat list answers."""

from __future__ import annotations

import os
from dataclasses import dataclass

from azure.cosmos import CosmosClient
from dotenv import load_dotenv


@dataclass(frozen=True)
class VegaActiveRelease:
    release_id: str
    countries: list[str]


class VegaProjectStore:
    def __init__(self) -> None:
        load_dotenv()
        endpoint = os.getenv("COSMOS_ENDPOINT", "").strip()
        key = os.getenv("COSMOS_KEY", "").strip()
        database = os.getenv("COSMOS_DATABASE", "").strip()
        records = os.getenv("COSMOS_VEGA_RECORDS_CONTAINER", "").strip() or "vega_project_records"
        if not (endpoint and key and database and records):
            self._rows = None
            return
        client = CosmosClient(endpoint, credential=key)
        self._rows = client.get_database_client(database).get_container_client(records)

    @property
    def available(self) -> bool:
        return self._rows is not None

    def active_release(self) -> VegaActiveRelease | None:
        if not self._rows:
            return None
        try:
            item = self._rows.read_item("active", partition_key="META")
        except Exception:
            return None
        release_id = str(item.get("active_release_id") or "").strip()
        countries = item.get("countries") or []
        if not release_id:
            return None
        return VegaActiveRelease(release_id=release_id, countries=list(countries))

    def list_operations(
        self,
        *,
        iso3: str,
        release_id: str,
        funder: str,
        active_only: bool,
        city: str | None,
        limit: int = 20,
    ) -> list[dict]:
        if not self._rows:
            return []
        query = (
            "SELECT c.record_id, c.record_type, c.source_id, c.source_url, c.title, c.provider, c.status, "
            "c.iso3, c.funders, c.description "
            "FROM c WHERE c.iso3 = @iso3 AND c.release_id = @release "
            "AND (c.record_type = 'project' OR c.record_type = 'program') "
            "AND ARRAY_CONTAINS(c.funders, @funder)"
        )
        params = [
            {"name": "@iso3", "value": iso3},
            {"name": "@release", "value": release_id},
            {"name": "@funder", "value": funder},
        ]
        if active_only:
            query += " AND c.status = 'Active'"
        if city:
            query += " AND (CONTAINS(c.title, @city, true) OR CONTAINS(c.description, @city, true))"
            params.append({"name": "@city", "value": city})
        query += " ORDER BY c.title"
        items = self._rows.query_items(query=query, parameters=params, partition_key=iso3)
        return [row for _, row in zip(range(limit), items)]

    def list_reports(self, *, iso3: str, release_id: str) -> list[dict]:
        if not self._rows:
            return []
        query = (
            "SELECT c.operation_id, c.title, c.report_type, c.date, c.source_url "
            "FROM c WHERE c.iso3 = @iso3 AND c.release_id = @release AND c.record_type = 'report'"
        )
        params = [{"name": "@iso3", "value": iso3}, {"name": "@release", "value": release_id}]
        return list(self._rows.query_items(query=query, parameters=params, partition_key=iso3))
