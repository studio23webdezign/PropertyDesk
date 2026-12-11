"""Read-only, link-first inspection of eThekwini EDGE attachments.

Downloads are held in memory only. This module never writes attachment bytes,
provider records, or ingestion runs. It reports document structure and privacy
signals so extraction profiles can be reviewed separately.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import zipfile
from collections import Counter
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import urlsplit
from xml.etree import ElementTree

from app import db
from app.connectors.http import SafeHttpClient, SourceFetchError

SOURCE_ID = "ethekwini-edge-open-data"
SOURCE_HOST = "datasets.edge.durban"
MAX_ATTACHMENT_BYTES = 50_000_000
MAX_ZIP_MEMBERS = 10_000
MAX_ZIP_UNCOMPRESSED_BYTES = 250_000_000
PROFILE_SAMPLE_ROWS = 100
MAX_XLSX_SCAN_ROWS = 5_000
MAX_XLSX_SCAN_COLUMNS = 256

SENSITIVE_HEADER_TERMS = (
    "owner", "applicant", "beneficiary", "surname", "first name", "firstname",
    "last name", "email", "telephone", "phone", "mobile", "identity",
    "id number", "passport", "account number", "property id", "property number",
    "stand number", "erf number", "property address", "street address",
    "postal address", "contact person", "claimant", "account holder",
)
SENSITIVE_VALUE_PATTERNS = {
    "email_like_values": re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I),
    "south_african_id_like_values": re.compile(r"(?<!\d)\d{13}(?!\d)"),
    "phone_like_values": re.compile(r"(?<!\w)(?:\+27|0)[1-8]\d{8}(?!\d)"),
}


def _normalise_header(value: Any, index: int) -> str:
    header = " ".join(str(value or "").strip().split())
    if not header:
        return f"column_{index}"
    return header


def _sensitive_headers(headers: list[str]) -> list[str]:
    flagged = []
    for header in headers:
        words = re.sub(r"[^a-z0-9]+", " ", header.casefold()).strip()
        if any(term in words for term in SENSITIVE_HEADER_TERMS):
            flagged.append(header)
    return flagged


def _type_name(value: Any) -> str:
    if value is None or value == "":
        return "empty"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if hasattr(value, "isoformat"):
        return "date_or_time"
    return "text"


def _column_profiles(headers: list[str], rows: list[tuple[Any, ...]]) -> list[dict[str, Any]]:
    profiles = []
    flagged = set(_sensitive_headers(headers))
    for index, header in enumerate(headers):
        types = Counter()
        nonempty = 0
        value_signals = Counter()
        for row in rows:
            value = row[index] if index < len(row) else None
            kind = _type_name(value)
            types[kind] += 1
            if kind != "empty":
                nonempty += 1
                if header not in flagged and isinstance(value, str):
                    for signal, pattern in SENSITIVE_VALUE_PATTERNS.items():
                        if pattern.search(value):
                            value_signals[signal] += 1
        profiles.append({
            "header": header,
            "sample_nonempty": nonempty,
            "sample_types": dict(types),
            "possible_sensitive_value_signals": dict(value_signals),
            "header_requires_privacy_review": header in flagged,
        })
    return profiles


def inspect_xlsx(content: bytes) -> dict[str, Any]:
    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    sheets = []
    try:
        for sheet in workbook.worksheets:
            declared_rows = sheet.max_row
            declared_columns = sheet.max_column
            scan_rows = min(declared_rows or (MAX_XLSX_SCAN_ROWS + 1), MAX_XLSX_SCAN_ROWS + 1)
            scan_columns = min(declared_columns or MAX_XLSX_SCAN_COLUMNS, MAX_XLSX_SCAN_COLUMNS)
            iterator = sheet.iter_rows(
                min_row=1,
                max_row=scan_rows,
                min_col=1,
                max_col=scan_columns,
                values_only=True,
            )
            first = next(iterator, None)
            if first is None:
                sheets.append({
                    "sheet": sheet.title,
                    "rows_after_header": 0,
                    "headers": [],
                    "scan_truncated": bool(
                        (declared_rows or 0) > MAX_XLSX_SCAN_ROWS + 1
                        or (declared_columns or 0) > MAX_XLSX_SCAN_COLUMNS
                    ),
                })
                continue
            heading_values = list(first)
            while heading_values and (heading_values[-1] is None or not str(heading_values[-1]).strip()):
                heading_values.pop()
            headers = [_normalise_header(value, i + 1) for i, value in enumerate(heading_values)]
            sample_rows = []
            row_count = 0
            for row in iterator:
                if not any(value is not None for value in row):
                    continue
                row_count += 1
                if len(sample_rows) < PROFILE_SAMPLE_ROWS:
                    sample_rows.append(tuple(row))
            scan_truncated = bool(
                (declared_rows or 0) > MAX_XLSX_SCAN_ROWS + 1
                or (declared_columns or 0) > MAX_XLSX_SCAN_COLUMNS
            )
            sheets.append({
                "sheet": sheet.title,
                "rows_after_header": row_count,
                "rows_after_header_scanned": row_count,
                "declared_max_row": declared_rows,
                "declared_max_column": declared_columns,
                "scan_limit_rows_including_header": MAX_XLSX_SCAN_ROWS + 1,
                "scan_limit_columns": MAX_XLSX_SCAN_COLUMNS,
                "scan_truncated": scan_truncated,
                "headers": headers,
                "sensitive_headers": _sensitive_headers(headers),
                "column_profiles": _column_profiles(headers, sample_rows),
            })
    finally:
        workbook.close()
    return {"format": "XLSX", "sheets": sheets}


def inspect_xls(content: bytes) -> dict[str, Any]:
    try:
        import xlrd
    except ImportError:
        return {"format": "XLS", "inspection_status": "unsupported_dependency", "required": "xlrd"}
    book = xlrd.open_workbook(file_contents=content, on_demand=True)
    sheets = []
    try:
        for sheet in book.sheets():
            if sheet.nrows == 0:
                sheets.append({"sheet": sheet.name, "rows_after_header": 0, "headers": []})
                continue
            headers = [_normalise_header(v, i + 1) for i, v in enumerate(sheet.row_values(0))]
            samples = [tuple(sheet.row_values(i)) for i in range(1, min(sheet.nrows, PROFILE_SAMPLE_ROWS + 1))]
            sheets.append({
                "sheet": sheet.name,
                "rows_after_header": max(sheet.nrows - 1, 0),
                "headers": headers,
                "sensitive_headers": _sensitive_headers(headers),
                "column_profiles": _column_profiles(headers, samples),
            })
    finally:
        book.release_resources()
    return {"format": "XLS", "sheets": sheets}


def inspect_csv(content: bytes) -> dict[str, Any]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252", errors="replace")
    stream = io.StringIO(text, newline="")
    reader = csv.reader(stream)
    first = next(reader, None)
    if first is None:
        return {"format": "CSV", "rows_after_header": 0, "headers": []}
    headers = [_normalise_header(v, i + 1) for i, v in enumerate(first)]
    samples = []
    row_count = 0
    for row in reader:
        if not any(value.strip() for value in row):
            continue
        row_count += 1
        if len(samples) < PROFILE_SAMPLE_ROWS:
            samples.append(tuple(row))
    return {
        "format": "CSV",
        "rows_after_header": row_count,
        "headers": headers,
        "sensitive_headers": _sensitive_headers(headers),
        "column_profiles": _column_profiles(headers, samples),
    }


def inspect_pdf(content: bytes) -> dict[str, Any]:
    try:
        from pypdf import PdfReader
    except ImportError:
        return {"format": "PDF", "inspection_status": "unsupported_dependency", "required": "pypdf"}
    reader = PdfReader(io.BytesIO(content), strict=False)
    text_chars = 0
    sensitive_signals = Counter()
    for page in reader.pages:
        page_text = page.extract_text() or ""
        text_chars += len(page_text)
        for name, pattern in SENSITIVE_VALUE_PATTERNS.items():
            sensitive_signals[name] += len(pattern.findall(page_text))
    return {
        "format": "PDF",
        "pages": len(reader.pages),
        "extracted_text_characters": text_chars,
        "possible_sensitive_value_signals": dict(sensitive_signals),
        "encrypted": reader.is_encrypted,
    }


def inspect_docx(content: bytes) -> dict[str, Any]:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        xml = ElementTree.fromstring(archive.read("word/document.xml"))
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paragraphs = xml.findall(".//w:p", ns)
    tables = xml.findall(".//w:tbl", ns)
    text_parts = ["".join(node.itertext()) for node in paragraphs]
    full_text = "\n".join(text_parts)
    signals = {name: len(pattern.findall(full_text)) for name, pattern in SENSITIVE_VALUE_PATTERNS.items()}
    return {
        "format": "DOCX",
        "paragraphs": len(paragraphs),
        "tables": len(tables),
        "text_characters": len(full_text),
        "possible_sensitive_value_signals": signals,
    }


def inspect_zip(content: bytes) -> dict[str, Any]:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        members = archive.infolist()
        total_uncompressed = sum(item.file_size for item in members)
        extensions = Counter(PurePosixPath(item.filename).suffix.lower() or "[no extension]" for item in members)
        return {
            "format": "ZIP",
            "members": len(members),
            "total_uncompressed_bytes": total_uncompressed,
            "extensions": dict(extensions),
            "member_preview": [item.filename for item in members[:50]],
            "archive_safety_status": (
                "within_limits"
                if len(members) <= MAX_ZIP_MEMBERS and total_uncompressed <= MAX_ZIP_UNCOMPRESSED_BYTES
                else "manual_review_required"
            ),
        }


def inspect_kml(content: bytes) -> dict[str, Any]:
    root = ElementTree.fromstring(content)
    placemarks = sum(1 for node in root.iter() if node.tag.rsplit("}", 1)[-1] == "Placemark")
    coordinate_nodes = sum(1 for node in root.iter() if node.tag.rsplit("}", 1)[-1] == "coordinates")
    return {"format": "KML", "placemarks": placemarks, "coordinate_elements": coordinate_nodes,
            "geometry_republication_review_required": True}


def detect_format(resource: dict[str, Any], content: bytes) -> str:
    metadata = resource.get("metadata") or {}
    hint = str(metadata.get("format") or "").strip().upper()
    if hint and hint not in {"", "UNKNOWN", "UNSPECIFIED"}:
        return hint
    url = str(metadata.get("download_url") or resource.get("source_url") or "")
    suffix = PurePosixPath(urlsplit(url).path).suffix.lower()
    by_suffix = {
        ".pdf": "PDF", ".xlsx": "XLSX", ".xls": "XLS", ".csv": "CSV",
        ".docx": "DOCX", ".zip": "ZIP", ".kml": "KML", ".mp4": "MP4",
        ".qgz": "QGIS", ".qgs": "QGIS",
    }
    if suffix in by_suffix:
        return by_suffix[suffix]
    if content.startswith(b"%PDF-"):
        return "PDF"
    if content.startswith(b"PK\x03\x04"):
        return "ZIP"
    if content.startswith(bytes.fromhex("D0CF11E0A1B11AE1")):
        return "XLS"
    if content.lstrip().startswith(b"<?xml") or content.lstrip().startswith(b"<kml"):
        return "KML"
    return "UNKNOWN"


def inspect_content(resource: dict[str, Any], content: bytes) -> dict[str, Any]:
    fmt = detect_format(resource, content)
    if fmt == "XLSX":
        result = inspect_xlsx(content)
    elif fmt == "XLS":
        result = inspect_xls(content)
    elif fmt == "CSV":
        result = inspect_csv(content)
    elif fmt == "PDF":
        result = inspect_pdf(content)
    elif fmt == "DOCX":
        result = inspect_docx(content)
    elif fmt == "ZIP":
        result = inspect_zip(content)
    elif fmt == "KML":
        result = inspect_kml(content)
    else:
        result = {"format": fmt, "inspection_status": "link_only_or_manual_review"}
    return result


def _resource_rows(resource_id: str | None, offset: int, limit: int, format_filter: str | None = None) -> list[dict[str, Any]]:
    params = {
        "select": "id,title,description,category,source_url,download_permitted,reuse_permission,metadata",
        "source_id": f"eq.{SOURCE_ID}",
        "order": "title.asc",
        "limit": str(limit),
        "offset": str(offset),
    }
    if resource_id:
        params["metadata->>resource_id"] = f"eq.{resource_id}"
    if format_filter:
        params["metadata->>format"] = f"eq.{format_filter.strip().upper()}"
    rows, _ = db._get_rows("pd_resources", params)
    return rows


def _download_url(resource: dict[str, Any]) -> str:
    metadata = resource.get("metadata") or {}
    url = metadata.get("download_url") or resource.get("source_url")
    if not isinstance(url, str):
        raise SourceFetchError("Resource has no official download URL.")
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != SOURCE_HOST or parsed.username or parsed.password:
        raise SourceFetchError("Resource URL is outside the approved EDGE host.")
    if parsed.port not in (None, 443):
        raise SourceFetchError("Non-standard source port is not allowed.")
    return url


def inspect_resource(resource: dict[str, Any], client: SafeHttpClient) -> dict[str, Any]:
    metadata = resource.get("metadata") or {}
    result: dict[str, Any] = {
        "resource_id": metadata.get("resource_id"),
        "title": resource.get("title"),
        "category": resource.get("category"),
        "catalogue_format": metadata.get("format") or "UNSPECIFIED",
        "source_url": resource.get("source_url"),
        "licence_id": metadata.get("license_id"),
        "download_permitted_flag": resource.get("download_permitted"),
        "reuse_permission": resource.get("reuse_permission"),
    }
    try:
        response = client.get(_download_url(resource))
        if response.status_code != 200:
            raise SourceFetchError(f"Unexpected source status {response.status_code}.")
        if len(response.content) > MAX_ATTACHMENT_BYTES:
            raise SourceFetchError("Attachment exceeded configured size limit.")
        result["downloaded_bytes_in_memory"] = len(response.content)
        result["inspection"] = inspect_content(resource, response.content)
        result["inspection_status"] = result["inspection"].get("inspection_status", "inspected_structure")
    except Exception as exc:
        result["inspection_status"] = "inspection_failed"
        result["error"] = str(exc)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only inspection of EDGE attachments; no ingestion occurs.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--resource-id")
    group.add_argument("--all", action="store_true")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=25)
    parser.add_argument("--format", dest="format_filter", help="Optional format filter, e.g. XLSX or PDF.")
    parser.add_argument("--output", help="Optional local JSON report path; contains metadata only, not attachment bytes.")
    args = parser.parse_args()
    if args.offset < 0 or not 1 <= args.limit <= 50:
        parser.error("--offset must be non-negative and --limit must be between 1 and 50.")

    reports = []
    resources_requested = 0
    with SafeHttpClient({SOURCE_HOST}, max_response_bytes=MAX_ATTACHMENT_BYTES, timeout=60.0) as client:
        if args.resource_id:
            resources = _resource_rows(args.resource_id, 0, 1)
            if not resources:
                parser.error("Resource ID was not found in the EDGE catalogue.")
            for resource in resources:
                reports.append(inspect_resource(resource, client))
                resources_requested += 1
        else:
            next_offset = args.offset
            while True:
                resources = _resource_rows(None, next_offset, args.limit, args.format_filter)
                if not resources:
                    break
                for resource in resources:
                    reports.append(inspect_resource(resource, client))
                    resources_requested += 1
                next_offset += len(resources)
                if len(resources) < args.limit:
                    break
    output = {
        "source_id": SOURCE_ID,
        "mode": "read_only_inspection",
        "offset": args.offset,
        "batch_size": args.limit,
        "format_filter": args.format_filter,
        "resources_requested": resources_requested,
        "resources": reports,
        "ingestion_performed": False,
        "attachment_bytes_persisted": False,
    }
    rendered = json.dumps(output, indent=2, ensure_ascii=False)
    if args.output:
        from pathlib import Path
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
