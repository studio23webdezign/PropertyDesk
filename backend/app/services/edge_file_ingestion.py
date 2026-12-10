"""Resumable download and indexing of Durban EDGE source files."""
import csv
import hashlib
import io
import json
import logging
import re
import zipfile
from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

import httpx

from app import db
from app.connectors.http import SourceFetchError
from app.connectors.repository import SupabaseConnectorRepository

LOG = logging.getLogger("propertydesk.edge")
SOURCE_ID = "ethekwini-edge-open-data"
EDGE_HOST = "datasets.edge.durban"
BUCKET = "propertydesk-source-files"
MAX_FILE_BYTES = 50 * 1024 * 1024
PAGE_SIZE = 5
ROW_BATCH = 250


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _db_request(method: str, path: str, *, params=None, payload=None, headers=None):
    base, key = db._configuration()
    merged = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
    }
    if headers:
        merged.update(headers)
    try:
        response = httpx.request(
            method, f"{base}/{path}", params=params, json=payload,
            headers=merged, timeout=60, follow_redirects=False, trust_env=False,
        )
        response.raise_for_status()
        return response.json() if response.content and "json" in response.headers.get("content-type", "") else response.content
    except (httpx.HTTPError, ValueError) as exc:
        raise db.DatabaseUnavailable("EDGE file persistence request failed.") from exc


def _download(url: str) -> tuple[bytes, str, str | None]:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != EDGE_HOST or parsed.username or parsed.password:
        raise SourceFetchError("EDGE resource URL is outside the approved host.")
    with httpx.Client(timeout=httpx.Timeout(20, connect=8), follow_redirects=False, trust_env=False) as client:
        with client.stream("GET", url, headers={"User-Agent": "PropertyDesk-DataConnector/0.1"}) as response:
            response.raise_for_status()
            length = response.headers.get("content-length")
            if length and int(length) > MAX_FILE_BYTES:
                raise OverflowError("file_exceeds_50mb")
            chunks = []
            size = 0
            for chunk in response.iter_bytes():
                size += len(chunk)
                if size > MAX_FILE_BYTES:
                    raise OverflowError("file_exceeds_50mb")
                chunks.append(chunk)
            return b"".join(chunks), response.headers.get("content-type", "application/octet-stream"), response.headers.get("last-modified")


def _json_value(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _tabular_rows(data: bytes, fmt: str) -> list[tuple[str, int, dict[str, Any]]]:
    rows: list[tuple[str, int, dict[str, Any]]] = []
    fmt = fmt.lower().strip().lstrip(".")
    if fmt in {"csv", "tsv"}:
        text = data.decode("utf-8-sig", errors="replace")
        dialect = csv.excel_tab if fmt == "tsv" else csv.excel
        reader = csv.DictReader(io.StringIO(text), dialect=dialect)
        for number, row in enumerate(reader, start=2):
            if number > 100001:
                break
            rows.append(("data", number, {str(k): _json_value(v) for k, v in row.items() if k is not None}))
        return rows
    if fmt in {"xls", "xlsx"}:
        try:
            import openpyxl
        except ImportError:
            LOG.warning("openpyxl is not installed; retaining workbook as source file only")
            return rows
        workbook = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        for sheet in workbook.worksheets:
            iterator = sheet.iter_rows(values_only=True)
            headers = [str(v).strip() if v is not None else f"column_{i+1}" for i, v in enumerate(next(iterator, ())) ]
            for number, values in enumerate(iterator, start=2):
                if number > 100001:
                    break
                payload = {headers[i]: _json_value(v) for i, v in enumerate(values) if i < len(headers)}
                if any(v is not None for v in values):
                    rows.append((sheet.title[:120], number, payload))
        workbook.close()
        return rows
    if fmt == "kml":
        root = ET.fromstring(data)
        for number, placemark in enumerate(root.findall(".//{*}Placemark"), start=1):
            payload = {}
            name = placemark.findtext("{*}name")
            desc = placemark.findtext("{*}description")
            if name:
                payload["name"] = name
            if desc:
                payload["description"] = desc
            for tag in ("Point", "LineString", "Polygon", "MultiGeometry"):
                node = placemark.find(f".//{{*}}{tag}")
                if node is not None:
                    coords = node.findtext(".//{*}coordinates")
                    if coords:
                        payload["geometry_type"] = tag
                        payload["coordinates"] = coords[:200000]
                        break
            rows.append(("features", number, payload))
    return rows


def _extract_pdf(data: bytes) -> str | None:
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
        return text[:500000] or None
    except Exception as exc:  # PDF parser failures should not discard the source file
        LOG.info("PDF text extraction unavailable: %s", type(exc).__name__)
        return None


def _record_key(sheet: str, row_number: int, payload: dict[str, Any]) -> str:
    canonical = json.dumps([sheet, row_number, payload], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _insert_rows(resource_id: str, document_id: str, source_url: str, content_hash: str, rows):
    if not rows:
        return 0
    base_payloads = []
    for sheet, row_number, payload in rows:
        base_payloads.append({
            "resource_id": resource_id,
            "document_id": document_id,
            "record_key": _record_key(sheet, row_number, payload),
            "record_type": "tabular_row",
            "sheet_name": sheet,
            "row_number": row_number,
            "payload": payload,
            "source_url": source_url,
            "content_hash": content_hash,
        })
    inserted = 0
    for start in range(0, len(base_payloads), ROW_BATCH):
        chunk = base_payloads[start:start + ROW_BATCH]
        _db_request(
            "POST", "rest/v1/pd_dataset_records",
            params={"on_conflict": "resource_id,record_key"},
            payload=chunk,
            headers={"Prefer": "resolution=merge-duplicates,return=minimal", "Content-Type": "application/json"},
        )
        inserted += len(chunk)
    return inserted


def process_edge_job(job: dict, store, worker_id: str, *, max_files: int | None = None) -> bool:
    job_id = str(job["id"])
    run_id = str(job["retrieval_run_id"])
    checkpoint = job.get("checkpoint") or {}
    offset = int(checkpoint.get("offset", 0))
    total_downloaded = int(checkpoint.get("downloaded", 0))
    total_rows = int(checkpoint.get("rows_inserted", 0))
    total_failed = int(checkpoint.get("failed", 0))
    processed_this_call = 0
    repository = SupabaseConnectorRepository()

    while True:
        resources = _db_request(
            "GET", "rest/v1/pd_resources",
            params={
                "select": "id,title,source_url,metadata",
                "source_id": f"eq.{SOURCE_ID}",
                "order": "id.asc",
                "limit": str(PAGE_SIZE),
                "offset": str(offset),
            },
        )
        if not isinstance(resources, list) or not resources:
            break

        for resource in resources:
            resource_id = resource["id"]
            meta = resource.get("metadata") or {}
            url = meta.get("download_url") or resource.get("source_url")
            doc_rows = _db_request(
                "GET", "rest/v1/pd_documents",
                params={"select": "id,download_status", "resource_id": f"eq.{resource_id}", "limit": "1"},
            )
            if not isinstance(doc_rows, list) or not doc_rows:
                total_failed += 1
                offset += 1
                checkpoint = {"offset": offset, "downloaded": total_downloaded, "rows_inserted": total_rows, "failed": total_failed}
                store.update(job_id, worker_id, {"checkpoint": checkpoint, "progress": {"resources_processed": offset, "files_stored": total_downloaded, "tabular_rows_inserted": total_rows, "failed": total_failed}, "locked_at": _now()})
                continue
            document_id = doc_rows[0]["id"]
            if doc_rows[0].get("download_status") == "stored":
                offset += 1
                checkpoint = {"offset": offset, "downloaded": total_downloaded, "rows_inserted": total_rows, "failed": total_failed}
                store.update(job_id, worker_id, {"checkpoint": checkpoint, "progress": {"resources_processed": offset, "files_stored": total_downloaded, "tabular_rows_inserted": total_rows, "failed": total_failed}, "locked_at": _now()})
                continue
            try:
                data, content_type, last_modified = _download(url)
                checksum = hashlib.sha256(data).hexdigest()
                path_name = PurePosixPath(urlsplit(url).path).name or f"{resource_id}.bin"
                safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", path_name)[:160]
                object_path = f"ethekwini-edge-open-data/{resource_id}/{safe_name}"
                base, key = db._configuration()
                upload = httpx.post(
                    f"{base}/storage/v1/object/{BUCKET}/{object_path}",
                    content=data,
                    headers={
                        "apikey": key,
                        "Authorization": f"Bearer {key}",
                        "Content-Type": content_type,
                        "x-upsert": "true",
                    },
                    timeout=120,
                    follow_redirects=False,
                    trust_env=False,
                )
                upload.raise_for_status()

                fmt = str(meta.get("format") or safe_name.rsplit(".", 1)[-1]).lower()
                parsed_rows = _tabular_rows(data, fmt)
                extracted_text = _extract_pdf(data) if fmt == "pdf" else None
                inserted_rows = _insert_rows(resource_id, document_id, url, checksum, parsed_rows)
                document_patch = {
                    "storage_bucket": BUCKET,
                    "storage_path": object_path,
                    "content_type": content_type,
                    "download_status": "stored",
                    "downloaded_at": _now(),
                    "retrieved_at": _now(),
                    "file_size_bytes": len(data),
                    "checksum_sha256": checksum,
                    "extracted_text": extracted_text,
                }
                _db_request(
                    "PATCH", "rest/v1/pd_documents",
                    params={"resource_id": f"eq.{resource_id}"},
                    payload=document_patch,
                    headers={"Prefer": "return=minimal", "Content-Type": "application/json"},
                )
                total_downloaded += 1
                total_rows += inserted_rows
            except OverflowError:
                _db_request(
                    "PATCH", "rest/v1/pd_documents",
                    params={"resource_id": f"eq.{resource_id}"},
                    payload={"download_status": "too_large"},
                    headers={"Prefer": "return=minimal", "Content-Type": "application/json"},
                )
                total_failed += 1
            except Exception as exc:
                LOG.warning("EDGE resource %s failed: %s", resource_id, type(exc).__name__)
                _db_request(
                    "PATCH", "rest/v1/pd_documents",
                    params={"resource_id": f"eq.{resource_id}"},
                    payload={"download_status": "failed"},
                    headers={"Prefer": "return=minimal", "Content-Type": "application/json"},
                )
                total_failed += 1

            processed_this_call += 1
            offset += 1
            checkpoint = {"offset": offset, "downloaded": total_downloaded, "rows_inserted": total_rows, "failed": total_failed}
            store.update(job_id, worker_id, {
                "checkpoint": checkpoint,
                "progress": {
                    "source": SOURCE_ID, "resources_processed": offset,
                    "resources_total": 206, "files_stored": total_downloaded,
                    "tabular_rows_inserted": total_rows, "failed": total_failed,
                },
                "locked_at": _now(),
            })
            if max_files is not None and processed_this_call >= max_files:
                store.requeue_checkpointed(job_id, worker_id)
                return False

        if len(resources) < PAGE_SIZE:
            break

    status = "partial" if total_failed else "succeeded"
    repository.finish_run(
        run_id, status=status, records_seen=offset,
        records_created=total_downloaded + total_rows,
        records_updated=0, records_skipped=total_failed,
        error_summary=f"{total_failed} resources failed or exceeded the file size limit." if total_failed else None,
    )
    store.update(job_id, worker_id, {
        "status": status,
        "checkpoint": checkpoint,
        "progress": {
            "resources_processed": offset, "resources_total": 206,
            "files_stored": total_downloaded, "tabular_rows_inserted": total_rows,
            "failed": total_failed,
        },
        "finished_at": _now(), "locked_by": None, "locked_at": None, "last_error": None,
    })
    return True
