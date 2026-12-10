"""Collect historical official country-report text with disclosure-date cutoffs.

This is an explicit local preparation job. No requests are made during scoring.
One report per country/disclosure year is selected without consulting outcomes.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.parse import urljoin

import httpx

from backend.app.services.debt_reports import CATALOG_URL, official_pdf_url

TOPICS = ("macro poverty outlook", "economic update", "economic monitor", "country economic memorandum",
          "public finance review", "public expenditure review")


def get(client, url, **params):
    for attempt in range(3):
        try:
            response = client.get(url, params=params)
            if response.is_redirect:
                return response
            response.raise_for_status()
            return response
        except httpx.HTTPError:
            if attempt == 2:
                raise
            time.sleep(attempt + 1)


def collect(output: Path, start: int, as_of: date, max_reports: int, queries: list[str]):
    output.parent.mkdir(parents=True, exist_ok=True)
    cached = json.loads(output.read_text()) if output.exists() else {"reports": []}
    by_url = {row["text_url"]: row for row in cached["reports"]}
    with httpx.Client(timeout=60, follow_redirects=False,
                      headers={"User-Agent": "SovereignRisk/0.1 (local economic research)"}) as client:
        catalog = get(client, "https://api.worldbank.org/v2/country", format="json", per_page=400).json()[1]
        codes = {row["iso2Code"]: row["id"] for row in catalog if row["region"]["id"] != "NA"}
        chosen = {}
        for row in by_url.values():
            available = date.fromisoformat(row["available_date"])
            if available <= as_of:
                key = (row["country_iso3"], available.year)
                old = chosen.get(key)
                if old is None or row["available_date"] > old["available_date"]:
                    chosen[key] = row
        for query in queries:
            offset, total = 0, 1
            while offset < total:
                payload = get(client, CATALOG_URL, format="json", qterm=query,
                              rows=500, os=offset, strdate=f"{start}-01-01", enddate=as_of.isoformat(),
                              srt="docdt", order="asc",
                              fl="id,docdt,disclosure_date,count,display_title,countrycode,pdfurl,txturl").json()
                total = int(payload.get("total", 0))
                for key, row in payload.get("documents", {}).items():
                    if key == "facets" or not isinstance(row, dict):
                        continue
                    title = row.get("display_title", "")
                    if not any(term in title.lower() for term in TOPICS):
                        continue
                    code = codes.get(row.get("countrycode"))
                    if code is None:
                        continue  # Never attribute a regional report to one country.
                    try:
                        document = date.fromisoformat(row["docdt"][:10])
                        disclosed = date.fromisoformat(row["disclosure_date"][:10])
                        available = max(document, disclosed)
                        if available > as_of:
                            continue
                        url = official_pdf_url(row["pdfurl"])
                        text_url = row["txturl"].replace("http://", "https://").replace(
                            "https://documents.worldbank.org/", "https://documents1.worldbank.org/")
                        text_url = text_url.replace("/text/", "/txt/")
                        # Reuse the official-host validator for the text endpoint too.
                        text_url = official_pdf_url(text_url)
                    except (KeyError, TypeError, ValueError):
                        continue  # Unknown availability is not assumed to be old.
                    candidate = dict(country_iso3=code, title=title, document_date=document.isoformat(),
                        available_date=available.isoformat(), pdf_url=url, text_url=text_url)
                    key = (code, available.year)
                    old = chosen.get(key)
                    if old is None or (candidate["available_date"], candidate["text_url"]) > (old["available_date"], old["text_url"]):
                        chosen[key] = candidate
                offset += 500
                print(f"Catalog ({query}): {min(offset, total)}/{total}; country-year candidates: {len(chosen)}", flush=True)
        candidates = sorted(chosen.values(), key=lambda row: (row["available_date"], row["country_iso3"]))[:max_reports]

        def download(row):
            if row["text_url"] in by_url:
                return by_url[row["text_url"]]
            try:
                url = row["text_url"]
                for _ in range(5):
                    response = get(client, url)
                    if response.is_redirect:
                        url = official_pdf_url(urljoin(url, response.headers["location"]))
                    else:
                        break
                else:
                    return None
                if len(response.content) > 8 * 1024 * 1024 or "<html" in response.text[:500].lower():
                    return None
                text = re.sub(r"\s+", " ", response.text.replace("\x00", " ")).strip()
                if len(text) < 300:
                    return None
                return {**row, "text": text, "content_sha256": hashlib.sha256(response.content).hexdigest()}
            except (httpx.HTTPError, ValueError):
                return None

        records = []
        with ThreadPoolExecutor(max_workers=3) as pool:
            for number, record in enumerate(pool.map(download, candidates), 1):
                if record:
                    records.append(record)
                if number % 25 == 0:
                    temporary = output.with_suffix(".tmp")
                    temporary.write_text(json.dumps({"schema_version": 1, "reports": records}), encoding="utf-8")
                    temporary.replace(output)
                    print(f"Text files: {number}/{len(candidates)}; readable: {len(records)}", flush=True)
    payload = {"schema_version": 1, "as_of_date": as_of.isoformat(), "reports": records,
               "limitation": "Disclosure dates bound availability. Retrieved OCR text may reflect later corrections; original publication bytes are not independently verified."}
    temporary = output.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload), encoding="utf-8")
    temporary.replace(output)
    print(f"Saved {len(records)} dated country reports to {output}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("app/backend/data/scenario-corpus/reports.json"))
    parser.add_argument("--start-year", type=int, default=2010)
    parser.add_argument("--as-of-date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--max-reports", type=int, default=2000)
    parser.add_argument("--query", action="append", help="Repeat to include additional official economic report families")
    args = parser.parse_args()
    collect(args.output, args.start_year, args.as_of_date, args.max_reports,
            args.query or ["macro poverty outlook"])


if __name__ == "__main__":
    main()
