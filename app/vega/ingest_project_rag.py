"""Collect project evidence into a local snapshot and publish it to Azure."""

import argparse
from collections import Counter
from datetime import date
from io import BytesIO
import json
import logging
import math
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
from urllib.parse import urljoin, urlsplit

import httpx
from dotenv import load_dotenv
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from project_sources import (
    IMF_REPORTS, adb_feeds, adb_projects, day, digest, imf_index, imf_programs,
    name_key, stable_id, wb_projects, wb_ratings, wb_reports,
)

ROOT = Path(__file__).resolve().parents[2]
MPO_SOURCE = "https://data360.worldbank.org/en/dataset/WB_MPO"
COUNTRIES_SOURCE = "https://api.worldbank.org/v2/country"
PDF_LIMIT = 32 * 1024 * 1024
PUBLIC_DOMAINS = ("worldbank.org", "adb.org", "imf.org")
DEFAULT_COUNTRIES = ["BRA", "ETH", "HND", "IND", "VNM", "ZAF"]
# IMF spellings that differ from the World Bank country catalog.
IMF_ALIASES = {
    "BHS": "Bahamas, The", "CPV": "Cabo Verde", "EGY": "Egypt",
    "GMB": "Gambia, The", "IRN": "Iran, Islamic Republic of",
    "KGZ": "Kyrgyz Republic", "KOR": "Korea", "LAO": "Lao P.D.R.",
    "RUS": "Russian Federation", "SVK": "Slovak Republic",
    "VEN": "Venezuela, República Bolivariana de", "VNM": "Vietnam", "YEM": "Yemen",
}


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode()


def public_url(url):
    parsed = urlsplit(url)
    host = parsed.hostname or ""
    if (parsed.scheme not in {"http", "https"} or parsed.username or parsed.password
            or parsed.port not in (None, 443)
            or not any(host == domain or host.endswith("." + domain) for domain in PUBLIC_DOMAINS)):
        raise ValueError("Expected an HTTPS URL on an official World Bank, ADB or IMF domain")
    return parsed._replace(scheme="https", fragment="").geturl()


def fetch(client, url, limit):
    # Check every redirect as well as the initial public source.
    for _ in range(3):
        try:
            return fetch_once(client, url, limit)
        except httpx.HTTPStatusError as error:
            if error.response.status_code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(2)
        except (httpx.TimeoutException, httpx.NetworkError):
            time.sleep(2)
    return fetch_once(client, url, limit)


def fetch_once(client, url, limit):
    for _ in range(5):
        with client.stream("GET", public_url(url)) as response:
            if response.is_redirect:
                url = urljoin(url, response.headers["location"])
                continue
            response.raise_for_status()
            result = bytearray()
            for block in response.iter_bytes():
                result.extend(block)
                if len(result) > limit:
                    raise ValueError("Download exceeded its size limit")
            return bytes(result)
    raise ValueError("Too many redirects")


def save_file(root, path, content):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return {"path": path, "sha256": digest(content), "bytes": len(content)}


def pdf_chunks(content):
    reader = PdfReader(BytesIO(content))
    if reader.is_encrypted or len(reader.pages) > 500:
        raise ValueError("Encrypted PDF or PDF exceeds the 500-page limit")
    for number, page in enumerate(reader.pages, start=1):
        text = " ".join((page.extract_text() or "").replace("\x00", "").split())
        if len(text) < 50:
            continue
        for start in range(0, len(text), 1200):
            yield number, text[start:start + 1400]
            if start + 1400 >= len(text):
                break


def collect(args):
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    if args.output.exists():
        raise ValueError("Choose a new --output directory for this collection")
    if args.reports_per_country < 0:
        raise ValueError("--reports-per-country must be zero or greater")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    with tempfile.TemporaryDirectory(prefix="vega-rag-", dir=args.output.parent) as staging:
        root = Path(staging)
        with httpx.Client(timeout=60, transport=httpx.HTTPTransport(retries=2)) as client:
            raw = {}

            def get(url, name, **params):
                url = str(httpx.URL(url, params=params)) if params else url
                key = stable_id(url)
                if key not in raw:
                    file = save_file(root, f"raw/{key}-{name}", fetch(client, url, 128 * 1024 * 1024))
                    raw[key] = {**file, "source_url": url}
                return (root / raw[key]["path"]).read_bytes()

            country_payload = json.loads(get(COUNTRIES_SOURCE, "countries.json", format="json", per_page=400))
            if int(country_payload[0]["pages"]) != 1:
                raise ValueError("Country catalog needs pagination")
            countries = {row["id"]: row for row in country_payload[1] if row["region"]["id"] != "NA"}
            selected = sorted(countries if args.countries == ["all"] else set(args.countries))
            unknown = set(selected) - countries.keys()
            if unknown:
                raise ValueError(f"Unknown country codes: {', '.join(sorted(unknown))}")
            if args.world_bank_only and args.imf_members:
                raise ValueError("--imf-members requires IMF collection")
            ratings = wb_ratings(get)
            adb = {} if args.world_bank_only else adb_feeds(get)
            members, imf_date = ({}, None) if args.world_bank_only else imf_index(get)
            overrides = json.loads(args.imf_members.read_text(encoding="utf-8")) if args.imf_members else {}
            if not isinstance(overrides, dict) or any(
                key not in countries or not re.fullmatch(r"\d+", str(value)) for key, value in overrides.items()
            ):
                raise ValueError("--imf-members must map World Bank ISO3 codes to numeric IMF member IDs")
            operations, finance, reports, coverage = [], [], [], []
            for iso3 in selected:
                country = countries[iso3]
                code = country["iso2Code"]
                wb, wb_funding = wb_projects(get, iso3, code)
                for project in wb:
                    rating = ratings.get(project["source_id"])
                    if rating:
                        project["evaluations"] = rating
                adb_rows, adb_funding, adb_reports = adb_projects(get, iso3, code, adb[code]) if code in adb else ([], [], [])
                member = overrides.get(iso3) or members.get(name_key(IMF_ALIASES.get(iso3, country["name"])))
                imf, imf_funding = imf_programs(get, iso3, str(member), imf_date) if member else ([], [])
                operations.extend(wb + adb_rows + imf)
                finance.extend(wb_funding + adb_funding + imf_funding)
                if args.reports_per_country:
                    wb_ids = {row["source_id"] for row in wb}
                    reports.extend(wb_reports(get, iso3, code, wb_ids, args.reports_per_country, today))
                    ordered = sorted(adb_reports, key=lambda doc: doc["date"] or "", reverse=True)
                    adb_unique = {}
                    for doc in ordered:
                        if not doc["date"] or doc["date"] <= today:
                            adb_unique.setdefault((doc["source_id"], doc["url"]), doc)
                    reports.extend(list(adb_unique.values())[:args.reports_per_country])
                coverage.append({
                    "iso3": iso3, "country": country["name"],
                    "world_bank_records": len(wb), "adb_feed_found": code in adb,
                    "adb_records": len(adb_rows), "imf_member_matched": member is not None,
                    "imf_records": len(imf), "imf_as_of": imf_date if member else None,
                })
                print(f"{iso3}: {len(wb)} World Bank, {len(adb_rows)} ADB, {len(imf)} IMF", flush=True)

            known = {(row["iso3"], row["provider"], row["source_id"]): row for row in operations}
            if len(known) != len(operations):
                raise ValueError("Duplicate operation IDs within a country and provider")
            reports.extend(doc for doc in IMF_REPORTS if args.reports_per_country and
                           (doc["iso3"], doc["provider"], doc["source_id"]) in known)
            if args.reports:
                reports.extend(json.loads(args.reports.read_text(encoding="utf-8")))
            records = operations + finance
            chunks, pdfs, issues, downloads = [], {}, [], {}
            seen = set()
            for doc in reports:
                key = (doc["iso3"], doc["provider"], doc["source_id"])
                project = known.get(key)
                url = doc["url"]
                report_key = (key, url)
                if report_key in seen:
                    continue
                seen.add(report_key)
                if not project or not doc["title"].strip():
                    raise ValueError(f"Report manifest references an unknown operation or empty title: {key}")
                published = day(doc.get("date"))
                if doc.get("date") and (published is None or published > today):
                    raise ValueError(f"Invalid report date for {key}")
                evidence = {
                    "id": stable_id(project["id"], url), "operation_id": project["id"],
                    "iso3": key[0], "provider": key[1], "source_id": key[2], "record_type": "report",
                    "title": doc["title"], "date": published, "source_url": url,
                    "report_type": doc.get("report_type") or "Project report",
                    "status": "download_failed",
                }
                try:
                    evidence["source_url"] = public_url(url)
                    if url not in downloads:
                        request_url = evidence["source_url"]
                        if urlsplit(request_url).hostname == "documents.worldbank.org" and "/pdf/" in request_url:
                            request_url = request_url.replace("://documents.worldbank.org/", "://documents1.worldbank.org/", 1)
                        content = fetch(client, request_url, PDF_LIMIT)
                        if not content.startswith(b"%PDF-"):
                            raise ValueError("Source did not return a PDF")
                        checksum = digest(content)
                        if checksum not in pdfs:
                            pdfs[checksum] = save_file(root, f"pdf/{checksum}.pdf", content)
                        downloads[url] = checksum
                    file = pdfs[downloads[url]]
                    evidence.update(pdf_path=file["path"], pdf_sha256=file["sha256"], status="needs_ocr")
                    parts = list(pdf_chunks((root / file["path"]).read_bytes()))
                    evidence["pages_with_text"] = len({page for page, _ in parts})
                    evidence["status"] = "ready" if parts else "needs_ocr"
                    for index, (page, text) in enumerate(parts):
                        chunks.append({
                            **evidence, "id": stable_id(evidence["id"], index),
                            "report_id": evidence["id"], "record_type": "report_chunk",
                            "page": page, "text": text, "source_url": f"{evidence['source_url']}#page={page}",
                        })
                    if not parts:
                        issues.append({"source_id": key[2], "url": url, "status": "needs_ocr"})
                except (httpx.HTTPError, ValueError, PdfReadError) as error:
                    issue = (f"HTTP {error.response.status_code}" if isinstance(error, httpx.HTTPStatusError)
                             else type(error).__name__)
                    issues.append({"source_id": key[2], "url": url,
                                   "status": evidence["status"], "error": issue})
                records.append(evidence)

        mpo = json.loads(args.mpo_snapshot.read_text(encoding="utf-8"))
        for row in mpo["countries"]:
            if row["iso3"] in selected:
                records.append({
                    "id": stable_id("mpo", row["iso3"]), "iso3": row["iso3"], "record_type": "country_outlook",
                    "source_url": MPO_SOURCE, "edition": mpo["edition_name"], "outlook_year": mpo["outlook_year"],
                    "figures": row,
                })
        for item in operations:
            if not item["title"]:
                continue
            chunks.append({
                "id": stable_id(item["id"], "summary"), "iso3": item["iso3"], "record_type": "operation_summary",
                "operation_id": item["id"], "provider": item["provider"], "source_id": item["source_id"],
                "title": item["title"], "source_url": item["source_url"],
                "text": " ".join(filter(None, [item["title"], item["provider"], item.get("description")])),
            })
        if not operations:
            raise ValueError("No project or program records were collected")
        for rows in (records, chunks):
            if len({(row["iso3"], row["id"]) for row in rows}) != len(rows):
                raise ValueError("Duplicate output document IDs")
        files = [*raw.values(), *pdfs.values()]
        files.append(save_file(root, "mpo/risk.json", json_bytes(mpo)))
        files.append(save_file(root, "records.jsonl", b"".join(map(json_bytes, records))))
        files.append(save_file(root, "chunks.jsonl", b"".join(map(json_bytes, chunks))))
        manifest = {
            "schema_version": 1, "collected_on": today, "countries": selected,
                "providers": ["World Bank"] if args.world_bank_only else ["World Bank", "ADB", "IMF"],
            "coverage": coverage, "reports_per_country": args.reports_per_country,
            "record_counts": dict(Counter(row["record_type"] for row in records)),
            "chunk_counts": dict(Counter(row["record_type"] for row in chunks)),
            "report_issues": issues, "files": sorted(files, key=lambda f: f["path"]),
        }
        (root / "manifest.json").write_bytes(json_bytes(manifest))
        shutil.move(str(root), args.output)
    print(f"Collected {len(records)} records, {len(chunks)} search entries and {len(pdfs)} PDFs.")
    print(f"Review {args.output / 'manifest.json'} ({len(issues)} report issues).")


def required(name):
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(f"Set {name} in the environment or the root .env")
    return value


def settings_url(name):
    url = required(name).rstrip("/")
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username
            or parsed.password or parsed.query or parsed.fragment):
        raise ValueError(f"{name} must be an HTTPS resource URL")
    return url


def embed(client, inputs, deployment, dimensions, model=None):
    response = client.post("embeddings", json={"model": deployment, "input": inputs,
                                               "dimensions": dimensions})
    response.raise_for_status()
    payload = response.json()
    returned_model = payload["model"]
    rows = sorted(payload["data"], key=lambda item: item["index"])
    vectors = [row["embedding"] for row in rows]
    if (not returned_model or (model is not None and model != returned_model)
            or [row["index"] for row in rows] != list(range(len(inputs)))
            or any(len(vector) != dimensions or not all(math.isfinite(v) for v in vector)
                   for vector in vectors)):
        raise ValueError("Embedding response does not match the configured model or vector dimensions")
    return returned_model, vectors


def read_snapshot(directory, allow_report_gaps):
    manifest_bytes = (directory / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    if manifest.get("schema_version") != 1 or not manifest.get("countries"):
        raise ValueError("Expected a VEGA project RAG snapshot from collect")
    names = {file["path"] for file in manifest["files"]}
    if len(names) != len(manifest["files"]) or not {"records.jsonl", "chunks.jsonl"} <= names:
        raise ValueError("The manifest must list each artifact once, including both JSONL files")
    root = directory.resolve()
    for file in manifest["files"]:
        path = (directory / file["path"]).resolve()
        if not path.is_relative_to(root) or digest(path.read_bytes()) != file["sha256"]:
            raise ValueError(f"Missing or changed artifact: {file['path']}")
    records = [json.loads(line) for line in (directory / "records.jsonl").read_text(encoding="utf-8").splitlines()]
    search_rows = [json.loads(line) for line in (directory / "chunks.jsonl").read_text(encoding="utf-8").splitlines()]
    if not search_rows or not records:
        raise ValueError("The snapshot contains no searchable evidence")
    countries = set(manifest["countries"])
    for rows, count_field in ((records, "record_counts"), (search_rows, "chunk_counts")):
        if Counter(row["record_type"] for row in rows) != manifest[count_field]:
            raise ValueError(f"Snapshot rows do not match {count_field} in the manifest")
        if len({(row["iso3"], row["id"]) for row in rows}) != len(rows):
            raise ValueError("Duplicate snapshot document IDs within a country")
        if any(row["iso3"] not in countries for row in rows):
            raise ValueError("Snapshot row country is missing from the manifest")
    operations = {(row["iso3"], row["id"]) for row in records if row["record_type"] in {"project", "program"}}
    if any((row["iso3"], row["operation_id"]) not in operations for row in records + search_rows
           if "operation_id" in row):
        raise ValueError("A snapshot row references a missing project or program")
    reports = {(row["iso3"], row["id"]): row for row in records if row["record_type"] == "report"}
    for row in search_rows:
        if row["record_type"] == "report_chunk":
            report = reports.get((row["iso3"], row["report_id"]))
            if (not report or row["operation_id"] != report["operation_id"]
                    or row["pdf_path"] != report.get("pdf_path") or row["pdf_path"] not in names
                    or row["page"] < 1 or row["source_url"] != f"{report['source_url']}#page={row['page']}"):
                raise ValueError("A searchable passage is missing its original report or page citation")
    if not allow_report_gaps:
        if manifest["report_issues"]:
            raise ValueError("Review report_issues in manifest.json and pass --allow-report-gaps to accept them")
        if not manifest["chunk_counts"].get("report_chunk"):
            raise ValueError("The snapshot has no searchable PDF passages. Review the scope before accepting this gap.")
    return manifest_bytes, manifest, records, search_rows


def publish(args):
    manifest_bytes, manifest, records, search_rows = read_snapshot(args.snapshot, args.allow_report_gaps)
    from azure.core.exceptions import ResourceExistsError
    from azure.cosmos import CosmosClient, PartitionKey
    from azure.cosmos.exceptions import CosmosResourceNotFoundError
    from azure.storage.blob import BlobServiceClient, ContentSettings

    load_dotenv(ROOT / ".env", override=False)
    directory = args.snapshot

    endpoint = settings_url("AZURE_OPENAI_ENDPOINT")
    if not endpoint.endswith("/openai/v1"):
        if urlsplit(endpoint).path:
            raise ValueError("Use the Azure OpenAI resource root or its /openai/v1 URL")
        endpoint += "/openai/v1"
    embedding_deployment = required("AZURE_OPENAI_EMBEDDING_DEPLOYMENT")
    dimensions = int(os.getenv("VEGA_EMBEDDING_DIMENSIONS", "1536"))
    if not 1 <= dimensions <= 4096:
        raise ValueError("VEGA_EMBEDDING_DIMENSIONS must be between 1 and 4096")
    connection = required("AZURE_STORAGE_CONNECTION_STRING")
    cosmos_endpoint, cosmos_key = settings_url("COSMOS_ENDPOINT"), required("COSMOS_KEY")
    database_name = required("COSMOS_DATABASE")
    blob_name = os.getenv("BLOB_VEGA_RAG_CONTAINER") or "vega-project-rag"
    rows_name = os.getenv("COSMOS_VEGA_RECORDS_CONTAINER") or "vega_project_records"
    vectors_name = os.getenv("COSMOS_VEGA_SEARCH_CONTAINER") or "vega_project_search"
    if (blob_name in {os.getenv("BLOB_INVOICES_CONTAINER"), os.getenv("BLOB_REPORTS_CONTAINER")}
            or len({rows_name, vectors_name}) != 2
            or {rows_name, vectors_name} & {os.getenv(key) for key in (
                "COSMOS_INVOICES_CONTAINER", "COSMOS_REPORT_CONTAINER", "COSMOS_CHUNKS_CONTAINER",
            )}):
        raise ValueError("Use separate VEGA containers for this corpus")

    print(f"Publishing to Blob {blob_name} and Cosmos {database_name}/{rows_name}, {vectors_name}.", flush=True)
    with httpx.Client(base_url=endpoint + "/", headers={"api-key": required("AZURE_OPENAI_API_KEY")},
                      timeout=60) as ai, CosmosClient(cosmos_endpoint, credential=cosmos_key) as cosmos, \
            BlobServiceClient.from_connection_string(connection) as storage:
        database = cosmos.get_database_client(database_name)
        database.read()
        vector_policy = {"vectorEmbeddings": [
            {"path": "/embedding", "dataType": "float32", "dimensions": dimensions, "distanceFunction": "cosine"}
        ]}
        index_policy = {
            "automatic": True, "indexingMode": "consistent", "includedPaths": [{"path": "/*"}],
            "excludedPaths": [{"path": "/embedding/*"}],
            "vectorIndexes": [{"path": "/embedding", "type": "quantizedFlat"}],
        }
        blob = storage.get_container_client(blob_name)
        rows_container = database.get_container_client(rows_name)
        vectors_container = database.get_container_client(vectors_name)

        # Check the embedding deployment before writing a release.
        model, probe = embed(ai, ["VEGA project research lookup"], embedding_deployment, dimensions)

        if args.create_containers:
            try:
                blob.create_container()
            except ResourceExistsError:
                pass
            database.create_container_if_not_exists(id=rows_name, partition_key=PartitionKey(path="/iso3"))
            database.create_container_if_not_exists(
                id=vectors_name, partition_key=PartitionKey(path="/iso3"),
                indexing_policy=index_policy, vector_embedding_policy=vector_policy,
            )
        blob_properties = blob.get_container_properties()
        if blob_properties.public_access:
            raise ValueError("The VEGA Blob container must be private")
        metadata = [container.read() for container in (rows_container, vectors_container)]
        if any(item["partitionKey"]["paths"] != ["/iso3"] or item.get("defaultTtl") not in (None, -1)
               for item in metadata):
            raise ValueError("VEGA Cosmos containers require /iso3 and no automatic expiration")
        vector_metadata = metadata[1]
        if (vector_policy["vectorEmbeddings"][0] not in
                vector_metadata.get("vectorEmbeddingPolicy", {}).get("vectorEmbeddings", [])
                or not any(index["path"] == "/embedding" for index in
                           vector_metadata.get("indexingPolicy", {}).get("vectorIndexes", []))):
            raise ValueError("Cosmos vector policy must match /embedding, cosine, float32 and the configured dimensions")

        release = stable_id(digest(manifest_bytes), endpoint, embedding_deployment, model, dimensions)
        prefix = f"project-rag/{release}"
        for path, checksum in [(item["path"], item["sha256"]) for item in manifest["files"]] + [
            ("manifest.json", digest(manifest_bytes))
        ]:
            content_type = {
                ".pdf": "application/pdf", ".json": "application/json", ".xml": "application/xml",
                ".jsonl": "application/x-ndjson", ".tsv": "text/tab-separated-values", ".html": "text/html",
            }.get(Path(path).suffix, "application/octet-stream")
            target = blob.get_blob_client(f"{prefix}/{path}")
            try:
                with (directory / path).open("rb") as stream:
                    target.upload_blob(stream, overwrite=False, metadata={"sha256": checksum},
                                       content_settings=ContentSettings(content_type=content_type))
            except ResourceExistsError:
                if target.get_blob_properties().metadata.get("sha256") != checksum:
                    raise ValueError(f"Blob content hash conflict for {path}") from None

        for row in records:
            doc = {**row, "id": f"{release}-{row['id']}", "record_id": row["id"], "release_id": release}
            if row.get("pdf_path"):
                doc["blob_path"] = f"{prefix}/{row['pdf_path']}"
            rows_container.upsert_item(doc)
        for start in range(0, len(search_rows), 32):
            batch = []
            for row in search_rows[start:start + 32]:
                doc = {**row, "id": f"{release}-{row['id']}", "record_id": row["id"], "release_id": release}
                if row.get("pdf_path"):
                    doc["blob_path"] = f"{prefix}/{row['pdf_path']}"
                try:
                    vectors_container.read_item(doc["id"], partition_key=row["iso3"])
                except CosmosResourceNotFoundError:
                    batch.append(doc)
            if batch:
                for attempt in range(4):
                    try:
                        _, vectors = embed(ai, [row["text"] for row in batch], embedding_deployment, dimensions, model)
                        break
                    except httpx.HTTPStatusError as error:
                        if error.response.status_code not in (429, 500, 502, 503, 504) or attempt == 3:
                            raise
                        time.sleep(2 ** (attempt + 1))
                for doc, vector in zip(batch, vectors, strict=True):
                    vectors_container.upsert_item({
                        **doc, "embedding": vector, "embedding_model": model,
                        "embedding_deployment": embedding_deployment,
                    })
            if start % 1024 == 0:
                print(f"Processed {min(start + 32, len(search_rows))}/{len(search_rows)} vector records.", flush=True)
        release_param = [{"name": "@release", "value": release}]
        for container, expected in ((rows_container, len(records)), (vectors_container, len(search_rows))):
            counts = list(container.query_items(
                "SELECT VALUE COUNT(1) FROM c WHERE c.release_id = @release",
                parameters=release_param, enable_cross_partition_query=True,
            ))
            if counts != [expected]:
                raise ValueError(f"Cosmos count mismatch for {container.id}: expected {expected}, got {counts}")
        for iso3 in sorted({row["iso3"] for row in search_rows}):
            hits = list(vectors_container.query_items(
                "SELECT TOP 1 c.id FROM c WHERE c.iso3 = @country AND c.release_id = @release "
                "ORDER BY VectorDistance(c.embedding, @vector)",
                parameters=release_param + [{"name": "@country", "value": iso3}, {"name": "@vector", "value": probe[0]}],
                partition_key=iso3,
            ))
            if not hits:
                raise ValueError(f"Cosmos vector check returned no record for {iso3}")

        if args.no_activate:
            print(f"Staged {release}: {len(records)} records and {len(search_rows)} vectors. Active release unchanged.")
            return

        rows_container.upsert_item({
            "id": "active", "iso3": "META", "record_type": "active_release", "active_release_id": release,
            "schema_version": manifest["schema_version"], "countries": manifest["countries"],
            "providers": manifest.get("providers", ["World Bank", "ADB", "IMF"]),
            "collected_on": manifest["collected_on"], "coverage": manifest["coverage"],
            "record_counts": manifest["record_counts"], "chunk_counts": manifest["chunk_counts"],
            "report_issue_count": len(manifest["report_issues"]), "blob_container": blob_name,
            "manifest_blob_path": f"{prefix}/manifest.json", "search_container": vectors_name,
            "embedding_deployment": embedding_deployment, "embedding_model": model, "embedding_dimensions": dimensions,
        })
    print(f"Activated {release}: {len(records)} records, {len(search_rows)} vectors and verified Blob manifest.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("collect", help="Pull official public sources into a local snapshot")
    build.add_argument("--output", type=Path, required=True)
    build.add_argument("--countries", nargs="+", default=DEFAULT_COUNTRIES, metavar="ISO3",
                       help=f"Country codes or 'all'. Default: {' '.join(DEFAULT_COUNTRIES)}.")
    build.add_argument("--reports-per-country", type=int, default=3, metavar="N",
                       help="Up to N PDFs of each World Bank report type and N ADB PDFs per country")
    build.add_argument("--reports", type=Path, help="JSON list of additional official report links")
    build.add_argument("--world-bank-only", action="store_true", help="Collect World Bank sources without ADB or IMF dependencies")
    build.add_argument("--imf-members", type=Path, help="JSON mapping of ISO3 codes to verified IMF member IDs")
    build.add_argument("--mpo-snapshot", type=Path, default=ROOT / "app/frontend/public/vega/risk.json")
    verify = commands.add_parser("verify", help="Check local snapshot integrity and page references without Azure")
    upload = commands.add_parser("publish", help="Archive the snapshot, embed evidence and activate it in Azure")
    for command in (verify, upload):
        command.add_argument("--snapshot", type=Path, required=True)
        command.add_argument("--allow-report-gaps", action="store_true", help="Accept disclosed PDF download or text gaps")
    upload.add_argument("--create-containers", action="store_true", help="Create only the dedicated VEGA containers")
    upload.add_argument("--no-activate", action="store_true", help="Stage and verify the Azure release without activating it")
    args = parser.parse_args()
    try:
        if args.command == "collect":
            args.countries = ["all" if code.lower() == "all" else code.upper() for code in args.countries]
            collect(args)
        elif args.command == "verify":
            _, manifest, records, search_rows = read_snapshot(args.snapshot, args.allow_report_gaps)
            print(f"Verified {', '.join(manifest['countries'])}: {len(records)} records, "
                  f"{len(search_rows)} search entries, {len(manifest['report_issues'])} report issues.")
        else:
            publish(args)
    except httpx.HTTPStatusError as error:
        endpoint = error.request.url.copy_with(query=None, fragment=None)
        parser.exit(1, f"{args.command} failed: HTTP {error.response.status_code} from {endpoint}.\n")
    except httpx.RequestError as error:
        endpoint = error.request.url.copy_with(query=None, fragment=None)
        parser.exit(1, f"{args.command} failed: {type(error).__name__} contacting {endpoint}.\n")
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"{args.command} failed: {error}\n")
    except Exception as error:
        if not type(error).__module__.startswith("azure."):
            raise
        status = getattr(error, "status_code", None)
        parser.exit(1, f"Azure publish failed: {type(error).__name__}"
                       f"{f' (HTTP {status})' if status else ''}. Check the runbook and Azure access.\n")


if __name__ == "__main__":
    main()
