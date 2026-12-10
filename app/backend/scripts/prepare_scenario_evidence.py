"""Explicitly prepare official report PDFs for local page-cited scenario context."""

import argparse
from datetime import date
import hashlib
import json
from pathlib import Path

from backend.app.services.debt_reports import download_pdf, extract_chunks, official_pdf_url


def prepare_reports(sources: list[dict], directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    output = directory / "index.json"
    existing = json.loads(output.read_text(encoding="utf-8")) if output.exists() else {"schema_version": 1, "reports": []}
    reports = {(report["country_iso3"], report["pdf_url"]): report for report in existing["reports"]}
    for source in sources:
        code = source["country_iso3"]
        if len(code) != 3 or not code.isascii() or not code.isalpha() or code != code.upper():
            raise ValueError("Use uppercase ISO3 country codes")
        published = date.fromisoformat(source["document_date"])
        if published > date.today():
            raise ValueError("Cannot index a future publication")
        url = official_pdf_url(source["pdf_url"])
        content = download_pdf(url)
        page_count, chunks = extract_chunks(content)
        digest = hashlib.sha256(content).hexdigest()
        (directory / f"{digest}.pdf").write_bytes(content)
        reports[(code, url)] = {
            "country_iso3": code, "title": source["title"], "document_date": published.isoformat(),
            "available_date": source.get("available_date", date.today().isoformat()),
            "pdf_url": url, "content_sha256": digest, "page_count": page_count, "chunks": chunks,
        }
        print(f"Indexed {code}: {page_count} PDF pages, {len(chunks)} passages", flush=True)
    # A failed refresh leaves the previous complete index available.
    temporary = directory / "index.tmp"
    temporary.write_text(json.dumps({"schema_version": 1, "reports": list(reports.values())},
                                    ensure_ascii=True), encoding="utf-8")
    temporary.replace(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", required=True, type=Path, help="JSON array of country/title/date/pdf_url records")
    parser.add_argument("--output", type=Path, default=Path("app/backend/data/scenario-evidence"))
    args = parser.parse_args()
    print(prepare_reports(json.loads(args.sources.read_text(encoding="utf-8")), args.output))


if __name__ == "__main__":
    main()
