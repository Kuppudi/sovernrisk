"""Normalize the official public feeds used by the VEGA project RAG collector."""

import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from html import unescape
import json
import re
from urllib.parse import urljoin
from xml.etree import ElementTree

WORLD_BANK = "https://search.worldbank.org/api/v2/projects"
DOCUMENTS = "https://search.worldbank.org/api/v3/wds"
RATINGS = "https://datacatalogapi.worldbank.org/dexapps/fone/api/apiservice"
ADB = "https://www.adb.org/terms-use"
IMF = "https://www.imf.org/external/np/fin/tad/extarr"
ADB_REF = "XM-DAC-46004"
WB_REPORT_TYPES = (
    "Implementation Completion and Results Report",
    "Implementation Status and Results Report",
    "Project Performance Assessment Report",
)
ADB_STATUS = {
    "1": "Pipeline", "2": "Active", "3": "Finalisation",
    "4": "Closed", "5": "Cancelled", "6": "Suspended",
}
# Published date and arrangement date come from IMF Country Report 20/226.
IMF_REPORTS = [{
    "iso3": "ZAF", "provider": "IMF", "source_id": "2020-07-27:rapid-financing-instrument",
    "title": "South Africa: Request for Purchase Under the Rapid Financing Instrument",
    "date": "2020-07-28", "report_type": "Staff report",
    "url": "https://www.imf.org/-/media/files/publications/cr/2020/english/1zafea2020003.pdf",
}]


def digest(content):
    return sha256(content).hexdigest()


def stable_id(*parts):
    return digest(json.dumps(parts, ensure_ascii=False).encode())[:32]


def day(value):
    if not value:
        return None
    value = str(value).strip()
    if not value:
        return None
    for fmt, part in (
        ("%Y-%m-%d", value[:10]), ("%m/%d/%Y", value.split()[0]),
        ("%b %d, %Y", value), ("%d-%b-%Y", value),
    ):
        try:
            return datetime.strptime(part, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def amount(value, scale=1):
    if value in (None, "", "-", "—", "…"):
        return None
    try:
        number = Decimal(str(value).strip().replace(",", "")) * scale
    except InvalidOperation as error:
        raise ValueError("Source returned an unrecognized amount") from error
    if not number.is_finite() or abs(number) > 10**16:
        raise ValueError("Source returned an invalid amount")
    return int(number) if number == int(number) else float(number)


def operation(iso3, provider, source_id, title, source_url, **fields):
    if not source_id or not title:
        raise ValueError(f"{provider} operation is missing its ID or title")
    return {
        "id": stable_id(provider, source_id), "iso3": iso3,
        "record_type": "program" if provider == "IMF" else "project",
        "provider": provider, "source_id": source_id, "title": title,
        "source_url": source_url, **fields,
    }


def funding(project, instrument_id, measure, value, currency, source_url, **fields):
    return {
        "id": stable_id(project["id"], instrument_id, measure),
        "operation_id": project["id"], "iso3": project["iso3"],
        "record_type": "funding", "provider": project["provider"],
        "instrument_id": instrument_id, "measure": measure, "amount": value,
        "currency": currency, "source_url": source_url, **fields,
    }


def wb_projects(get, iso3, iso2):
    projects, finance = [], []
    seen = set()
    offset = 0
    while True:
        page = json.loads(get(WORLD_BANK, "wb-projects.json", format="json", rows=100, os=offset,
                              countrycode_exact=iso2, sort="id", order="asc"))
        total = int(page["total"])
        records = page.get("projects", {})
        if not isinstance(records, dict) or (offset < total and not records):
            raise ValueError("World Bank Projects API returned an incomplete page")
        for row in records.values():
            sid = row["id"]
            if sid in seen:
                raise ValueError(f"World Bank Projects API repeated {sid} while paginating")
            seen.add(sid)
            if not re.fullmatch(r"P\d{6,}", sid):
                raise ValueError("Unexpected World Bank project identifier")
            abstract = row.get("project_abstract", {})
            if isinstance(abstract, dict):
                abstract = abstract.get("cdata!", "")
            url = f"https://projects.worldbank.org/en/projects-operations/project-detail/{sid}"
            status = str(row.get("status") or "")
            commitments = [(name, amount(row.get(field))) for name, field in
                           (("IBRD", "ibrdcommamt"), ("IDA", "idacommamt"))]
            funders = ["World Bank"] if status.casefold() in {"active", "closed"} and any(
                value is not None and value > 0 for _, value in commitments
            ) else []
            project = operation(
                iso3, "World Bank", sid, row["project_name"], url, status=status,
                funders=funders, description=str(abstract or "")[:4500],
                approved_on=day(row.get("boardapprovaldate")), end_date=day(row.get("closingdate")),
                instrument=row.get("lendinginstr"),
            )
            projects.append(project)
            for name, value in commitments:
                if funders and value is not None and value > 0:
                    finance.append(funding(project, name, "commitment", value, "USD", url, funder=name))
        offset += len(records)
        if offset >= total:
            return projects, finance


def wb_ratings(get):
    matches = {}
    pages = set()
    for skip in range(0, 100_000, 1000):
        payload = json.loads(get(RATINGS, "ieg-ratings.json", datasetId="DS00053",
                                 resourceId="RS00055", type="json", top=1000, skip=skip))
        rows = payload["data"]
        if not isinstance(rows, list) or (not rows and skip < int(payload["count"])):
            raise ValueError("IEG ratings API returned an incomplete page")
        page_id = stable_id(rows)
        if page_id in pages:
            raise ValueError("IEG ratings API repeated a page")
        pages.add(page_id)
        for row in rows:
            sid = row["project_id"]
            rating = {
                "outcome": row.get("outcome"), "evaluation_type": row.get("evaluation_type"),
                "evaluation_fy": row.get("evaluation_fy"), "as_of": day(row.get("as_of_date")),
                "source_url": "https://financesone.worldbank.org/d/DS00053",
            }
            entries = matches.setdefault(sid, [])
            if rating not in entries:
                entries.append(rating)
        if skip + len(rows) >= int(payload["count"]):
            return matches
        if len(rows) != 1000:
            raise ValueError("IEG ratings API returned an incomplete page")
    raise ValueError("IEG ratings API pagination exceeded the expected range")


def wb_reports(get, iso3, iso2, projects, limit, today):
    reports = []
    for report_type in WB_REPORT_TYPES:
        offset = 0
        matches = []
        while len(matches) < limit:
            page = json.loads(get(
                DOCUMENTS, "wb-reports.json", format="json", rows=50, os=offset,
                countrycode_exact=iso2, docty_exact=report_type, enddate=today,
                lang_exact="English", srt="docdt", order="desc",
                fl="id,display_title,pdfurl,docty,projectid,docdt,publishtoextweb_dt",
            ))
            rows = page.get("documents", {})
            if not isinstance(rows, dict):
                raise ValueError("Unexpected World Bank document catalog response")
            for row in rows.values():
                if not isinstance(row, dict):
                    continue
                published = day(row.get("publishtoextweb_dt") or row.get("docdt"))
                url = row.get("pdfurl")
                if not (published and published <= today and url and row.get("display_title")):
                    continue
                for sid in set(re.findall(r"P\d{6,}", str(row.get("projectid", "")))) & projects:
                    matches.append({
                        "iso3": iso3, "provider": "World Bank", "source_id": sid,
                        "title": row["display_title"], "date": published, "url": url,
                        "report_type": row.get("docty") or report_type,
                    })
            offset += len(rows)
            if offset >= int(page["total"]):
                break
            if not rows:
                raise ValueError("World Bank document catalog returned an incomplete page")
        reports.extend(matches[:limit])
    return reports


def adb_feeds(get):
    page = get(ADB, "adb-terms.html").decode("utf-8")
    feeds = dict(re.findall(r'href=["\']([^"\']*/iati/iati-activities-([a-z]{2})\.xml)["\']', page))
    if not feeds:
        raise ValueError("ADB IATI country feeds were not found")
    return {code.upper(): urljoin(ADB, url) for url, code in feeds.items()}


def adb_projects(get, iso3, iso2, source_url):
    root = ElementTree.fromstring(get(source_url, "adb-iati.xml"))
    if root.tag != "iati-activities":
        raise ValueError("Unexpected ADB IATI activity feed")
    projects, finance, reports = {}, [], []
    for activity in root.findall("iati-activity"):
        provider = activity.find("reporting-org")
        if provider is None or provider.get("ref") != ADB_REF:
            raise ValueError("Unexpected publisher in ADB IATI feed")
        recipients = [row.get("code") for row in activity.findall("recipient-country")]
        if iso2 not in recipients:
            continue
        activity_id = activity.findtext("iati-identifier", "")
        match = re.fullmatch(r"XM-DAC-46004-(\d{5}-\d{3})(?:-.+)?", activity_id)
        sid = match[1] if match else activity_id
        title = activity.findtext("title/narrative", "").strip()
        url = f"https://www.adb.org/projects/{sid}/main" if match else source_url
        project = projects.setdefault(sid, operation(
            iso3, "ADB", sid, title, url, statuses=[], activity_ids=[], funders=["ADB"],
            description=activity.findtext("description/narrative", "").strip()[:4500],
        ))
        if activity_id in project["activity_ids"]:
            raise ValueError(f"Duplicate ADB activity {activity_id}")
        project["activity_ids"].append(activity_id)
        status = activity.find("activity-status")
        label = ADB_STATUS.get(status.get("code")) if status is not None else None
        if label and label not in project["statuses"]:
            project["statuses"].append(label)
        for position, line in enumerate(activity.findall("transaction")):
            code = line.find("transaction-type")
            measure = {"2": "commitment", "3": "disbursement"}.get(code.get("code")) if code is not None else None
            if not measure:
                continue
            payer = line.find("provider-org")
            if payer is not None and payer.get("ref") not in (None, ADB_REF):
                continue
            if payer is not None and not payer.get("ref") and (
                payer.findtext("narrative", "").strip() != "Asian Development Bank"
            ):
                continue
            value = line.find("value")
            if value is None:
                continue
            currency = value.get("currency") or activity.get("default-currency")
            when = line.find("transaction-date")
            finance.append(funding(
                project, f"{activity_id}:{position}", measure, amount(value.text), currency,
                source_url, funder="ADB", date=day(when.get("iso-date")) if when is not None else None,
                multi_country=len(set(recipients)) > 1,
            ))
        for doc in activity.findall("document-link"):
            title = doc.findtext("title/narrative", "").strip()
            if not re.search(r"completion|evaluation|validation|performance|monitoring|progress", title, re.I):
                continue
            published = doc.find("document-date")
            for raw_url in doc.get("url", "").split(";"):
                url = raw_url.strip()
                if url and (doc.get("format") == "application/pdf" or url.lower().endswith(".pdf")):
                    reports.append({
                        "iso3": iso3, "provider": "ADB", "source_id": sid, "title": title,
                        "url": url, "date": day(published.get("iso-date")) if published is not None else None,
                        "report_type": "ADB project document",
                    })
    for project in projects.values():
        project["status"] = " / ".join(project.pop("statuses")) or None
    return list(projects.values()), finance, reports


def name_key(name):
    return re.sub(r"[^a-z0-9]+", "", unescape(name).lower())


def imf_index(get):
    page = get(IMF + "1.aspx", "imf-index.html").decode("utf-8")
    members = {
        name_key(name): code
        for code, name in re.findall(r'<option\s+value=["\'](\d+)["\'][^>]*>([^<]+)<', page, re.I)
    }
    dates = re.findall(r'<option\s+value=["\'](\d{4}-\d\d-\d\d)["\']', page, re.I)
    if not members or not dates:
        raise ValueError("Could not discover the official IMF members and reporting dates")
    return members, max(dates)


def imf_programs(get, iso3, code, as_of):
    params = {"date1key": as_of, "memberkey1": code}
    url = f"{IMF}2.aspx?date1key={as_of}&memberkey1={code}"
    payload = get(IMF + "2.aspx", "imf-lending.tsv", **params, tsvflag="Y").decode("utf-8-sig")
    lines = list(csv.reader(payload.splitlines(), delimiter="\t"))
    if not any("in thousands of sdr" in line[0].lower() for line in lines if line):
        if re.search(r"no (?:history of |outstanding )?lending (?:commitments|arrangements)", payload, re.I):
            return [], []
        raise ValueError("IMF export is not a recognized lending history in thousands of SDR")
    projects, finance = [], []
    for cells in lines:
        if len(cells) != 6:
            continue
        title, approved, end, *values = [cell.strip() for cell in cells]
        approved_on = day(approved)
        if not approved_on:
            if any(char.isdigit() for char in approved):
                raise ValueError("Could not parse an IMF arrangement date")
            continue
        sid = f"{approved_on}:{re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')}"
        end_date = day(end)
        project = operation(
            iso3, "IMF", sid, title, url, funders=["IMF"], approved_on=approved_on,
            end_date=end_date, status="Expired by reporting date" if end_date and end_date <= as_of else None,
            as_of=as_of,
        )
        projects.append(project)
        for measure, value in zip(("agreed", "drawn", "outstanding"), values):
            finance.append(funding(project, sid, measure, amount(value, 1000), "SDR", url,
                                   funder="IMF", as_of=as_of))
    return projects, finance
