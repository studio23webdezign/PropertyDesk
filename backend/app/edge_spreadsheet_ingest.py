"""Safe, link-first ingestion for approved Durban EDGE XLSX resources.

The source workbook is downloaded into memory only. Original files are never
written to disk or uploaded to Supabase. Run without --ingest to inspect sheets
and headers; ingestion is explicit and rejects potentially identifying columns.
"""
from __future__ import annotations

import argparse
import json
import logging
import re
from datetime import date, datetime, time
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from typing import Any
from urllib.parse import urlsplit

from openpyxl import load_workbook

from app import db
from app.connectors.http import SafeHttpClient, SourceFetchError
from app.connectors.repository import SupabaseConnectorRepository

SOURCE_ID = "ethekwini-edge-open-data"
SOURCE_HOST = "datasets.edge.durban"
BATCH_SIZE = 50
MAX_WORKBOOK_BYTES = 25_000_000
MAX_ROWS = 500_000
APPROVED_RESOURCE_IDS = {
    "d8aebd06-6d0d-4aef-8076-e7542691fa1d",  # Monthly building plan approvals
    "5f9c3685-094a-4562-8eaa-35860ec1ced3",  # Rentable office space
    "ad0f2369-b9a6-41aa-815a-81851995408b",  # Office vacancy rates
    "434026e6-7b26-4dc5-9247-13d6ea31697c",  # Electricity use
    "8b4550c2-5d70-4fc9-8146-93119411c360",  # Electricity use and revenue
    "45d6ea7a-09b3-4e1a-98d4-f3145811b296",  # N2 traffic counts
    "0f6ea92c-8dcc-4244-8e80-7cb69ad0de2e",  # M4 traffic counts
}
BLOCKED_HEADER_TERMS = (
    "owner", "applicant", "beneficiary", "surname", "firstname", "first name",
    "last name", "email", "telephone", "phone", "mobile", "identity", "id number",
    "passport", "account number", " id ", "property id", "property number",
    "stand number", " erf ", "erf number", "property address", "street address",
    "postal address", "contact person",
)


def _json_value(value: Any) -> Any:
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _headers_from_row(values: tuple[Any, ...] | list[Any]) -> list[str]:
    # Excel's used-range can include formatted but empty columns. Trim only
    # trailing blank headings; an interior blank remains ambiguous and fails.
    headings = list(values)
    while headings and (headings[-1] is None or not str(headings[-1]).strip()):
        headings.pop()
    return [_normalise_header(value, index + 1) for index, value in enumerate(headings)]


def _normalise_header(value: Any, index: int) -> str:
    text = " ".join(str(value or "").strip().split())
    if not text:
        raise ValueError(f"Blank column heading at column {index}.")
    return text


def _validate_headers(headers: list[str]) -> None:
    normalised = [h.casefold() for h in headers]
    if len(set(normalised)) != len(normalised):
        raise ValueError("Duplicate column headings; refusing ambiguous row mapping.")
    for header in normalised:
        # Treat spaces, underscores, hyphens and punctuation consistently so
        # variants such as "Property Address" and "stand_number" are blocked.
        words = re.sub(r"[^a-z0-9]+", " ", header).strip()
        padded = f" {words} "
        if any(term in padded for term in BLOCKED_HEADER_TERMS):
            raise ValueError(
                f"Potentially identifying column detected ({header!r}); "
                "this workbook is link-only until manually reviewed."
            )


def _load_resource(resource_id: str) -> dict[str, Any]:
    if resource_id not in APPROVED_RESOURCE_IDS:
        raise ValueError("This EDGE resource is not in the approved first-batch ingestion list.")
    rows, _ = db._get_rows(
        "pd_resources",
        {
            "select": "id,title,source_url,metadata",
            "source_id": f"eq.{SOURCE_ID}",
            "metadata->>resource_id": f"eq.{resource_id}",
            "limit": "1",
        },
    )
    if not rows:
        raise ValueError("EDGE resource ID was not found in the PropertyDesk catalogue.")
    row = rows[0]
    metadata = row.get("metadata") or {}
    download_url = metadata.get("download_url")
    if not isinstance(download_url, str):
        raise ValueError("Catalogue resource has no direct download URL.")
    parsed = urlsplit(download_url)
    if parsed.scheme != "https" or parsed.hostname != SOURCE_HOST or parsed.username or parsed.password:
        raise ValueError("Resource download URL is outside the approved EDGE host.")
    if str(metadata.get("format", "")).upper() != "XLSX":
        raise ValueError("Only XLSX resources are enabled; legacy XLS remains link-only.")
    license_id = str(metadata.get("license_id") or "").casefold()
    license_title = str(metadata.get("license_title") or "").casefold()
    if "cc-by" not in license_id and "creative commons attribution" not in license_title:
        raise ValueError("Resource licence is not verified as Creative Commons Attribution; link-only.")
    return row


def inspect_workbook(content: bytes) -> list[dict[str, Any]]:
    workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    report: list[dict[str, Any]] = []
    try:
        for sheet in workbook.worksheets:
            iterator = sheet.iter_rows(values_only=True)
            first = next(iterator, None)
            if not first:
                report.append({"sheet": sheet.title, "rows": 0, "headers": []})
                continue
            headers = _headers_from_row(first)
            nonempty_rows = sum(1 for row in iterator if any(v is not None for v in row))
            report.append({
                "sheet": sheet.title,
                "rows_after_header": nonempty_rows,
                "headers": headers,
                "pii_header_check": "blocked" if _has_blocked_header(headers) else "passed",
            })
    finally:
        workbook.close()
    return report


def _has_blocked_header(headers: list[str]) -> bool:
    try:
        _validate_headers(headers)
    except ValueError:
        return True
    return False


def ingest_workbook(
    content: bytes,
    *,
    resource: dict[str, Any],
    run_id: str,
    start_row: int = 2,
    batch_size: int = BATCH_SIZE,
) -> dict[str, int]:
    if batch_size != BATCH_SIZE:
        raise ValueError("Ingestion batch size is fixed at 50 records.")
    if start_row < 2:
        raise ValueError("start_row must be 2 or greater.")
    metadata = resource.get("metadata") or {}
    package = re.sub(r"[^a-z0-9]+", "_", str(metadata.get("package_name") or "edge")).strip("_")
    resource_id = str(metadata.get("resource_id") or "")
    dataset = f"edge_{package}_{resource_id[:8]}"
    source_url = metadata.get("download_url")
    source_updated = metadata.get("last_modified") or metadata.get("created")
    repository = SupabaseConnectorRepository()
    workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
    seen = written = created = updated = 0
    try:
        for sheet in workbook.worksheets:
            iterator = sheet.iter_rows(values_only=True)
            first = next(iterator, None)
            if not first:
                continue
            headers = _headers_from_row(first)
            _validate_headers(headers)
            batch: list[dict[str, Any]] = []
            for row_number, values in enumerate(iterator, start=2):
                if row_number < start_row or not any(v is not None for v in values):
                    continue
                if row_number > MAX_ROWS:
                    raise ValueError("Workbook exceeds the configured row safety limit.")
                record = {
                    header: _json_value(values[i] if i < len(values) else None)
                    for i, header in enumerate(headers)
                }
                record["_pd_source_sheet"] = sheet.title
                record["_pd_source_row"] = row_number
                batch.append(record)
                if len(batch) == BATCH_SIZE:
                    counts = repository.upsert_provider_records(
                        SOURCE_ID, dataset, "municipal_open_data",
                        batch, run_id, source_url, source_updated,
                    )
                    created += int(counts["created"])
                    updated += int(counts["updated"])
                    written += int(counts["upserted"])
                    seen += len(batch)
                    batch.clear()
            if batch:
                counts = repository.upsert_provider_records(
                    SOURCE_ID, dataset, "municipal_open_data",
                    batch, run_id, source_url, source_updated,
                )
                created += int(counts["created"])
                updated += int(counts["updated"])
                written += int(counts["upserted"])
                seen += len(batch)
    finally:
        workbook.close()
    return {"records_seen": seen, "records_upserted": written, "created": created, "updated": updated}


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect or ingest an approved EDGE XLSX resource.")
    parser.add_argument("--resource-id", required=True)
    parser.add_argument("--ingest", action="store_true", help="Persist records; default is inspection only.")
    parser.add_argument("--start-row", type=int, default=2, help="Resume from this worksheet row (header is row 1).")
    args = parser.parse_args()

    resource = _load_resource(args.resource_id)
    with SafeHttpClient({SOURCE_HOST}, max_response_bytes=MAX_WORKBOOK_BYTES) as client:
        response = client.get(resource["metadata"]["download_url"])
    if response.status_code != 200:
        raise SourceFetchError("EDGE workbook download failed.")
    report = inspect_workbook(response.content)
    print(json.dumps({"resource": resource["title"], "workbook": report}, indent=2, ensure_ascii=False))
    if not args.ingest:
        print("Inspection only. No records were written.")
        return
    for sheet in report:
        _validate_headers(sheet["headers"])
    repository = SupabaseConnectorRepository()
    run_id = repository.start_run(SOURCE_ID)
    try:
        result = ingest_workbook(
            response.content, resource=resource, run_id=run_id, start_row=args.start_row,
        )
        repository.finish_run(
            run_id, status="succeeded", records_seen=result["records_seen"],
            records_created=result["created"], records_updated=result["updated"],
            records_skipped=max(result["records_seen"] - result["records_upserted"], 0),
        )
    except Exception:
        repository.finish_run(
            run_id, status="failed", records_seen=0, records_created=0,
            records_updated=0, records_skipped=0,
            error_summary="EDGE spreadsheet ingestion failed; rerunning from row 2 is safe because record keys are deterministic.",
        )
        raise
    print(json.dumps({"run_id": run_id, **result}, indent=2))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
