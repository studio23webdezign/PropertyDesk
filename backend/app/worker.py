"""Postgres-queue worker for resumable National Treasury ingestion.

Run with: python -m app.worker
"""
import argparse
import logging
import os
import signal
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from app.connectors.http import SafeHttpClient
from app.connectors.national_treasury import (
    API_HOST, API_ROOT, MAX_SYNC_RECORDS, NationalTreasuryConnector,
)
from app.connectors.repository import SupabaseConnectorRepository
from app.db import DatabaseUnavailable
from app.ingestion_jobs import IngestionJobStore

LOG = logging.getLogger("propertydesk.ingestion")
PAGE_SIZE = 500
POLL_SECONDS = 3


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _error_code(exc: Exception) -> str:
    if isinstance(exc, DatabaseUnavailable):
        return "database_unavailable"
    if exc.__class__.__name__ == "SourceFetchError":
        return "provider_fetch_failed"
    if isinstance(exc, (ValueError, TypeError)):
        return "invalid_job_or_provider_response"
    return "worker_unexpected_error"


def process_job(job: dict[str, Any], store: IngestionJobStore, worker_id: str, *, max_pages: int | None = None) -> bool:
    if job.get("job_type") == "edge_file_download":
        from app.services.edge_file_ingestion import process_edge_job
        return process_edge_job(job, store, worker_id, max_files=max_pages)

    job_id = str(job["id"])
    run_id = str(job["retrieval_run_id"])
    source_id = str(job["source_id"])
    request = job.get("request_payload") or {}
    checkpoint = job.get("checkpoint") or {}
    datasets = list(request.get("datasets") or [])
    plan = (["municipalities"] if request.get("include_municipalities", True) else []) + datasets
    dataset_index = int(checkpoint.get("dataset_index", 0))
    page = int(checkpoint.get("page", 1))
    dataset_records = int(checkpoint.get("dataset_records", 0))
    records_seen = int(checkpoint.get("records_seen", 0))
    records_upserted = int(checkpoint.get("records_upserted", 0))
    records_created = int(checkpoint.get("records_created", 0))
    records_updated = int(checkpoint.get("records_updated", 0))
    processed = list(checkpoint.get("datasets_processed") or [])
    truncated = list(checkpoint.get("truncated_datasets") or [])
    source_updated = dict(checkpoint.get("source_last_updated") or {})

    repository = SupabaseConnectorRepository()
    connector = NationalTreasuryConnector()
    pages_processed = 0
    with SafeHttpClient({API_HOST}, max_response_bytes=5_000_000) as client:
        # Refresh catalogue metadata; this is bounded and safe to repeat on resume.
        for resource in connector.discover(client):
            repository.upsert_resource(source_id, resource)

        while dataset_index < len(plan):
            cube = plan[dataset_index]
            if cube not in source_updated:
                model = connector.fetch_cube_model(client, cube)
                updated = model.get("last_updated")
                source_updated[cube] = updated if isinstance(updated, str) else None

            page_payload = connector.fetch_facts_page(
                client,
                cube,
                page=page,
                page_size=PAGE_SIZE,
                municipality_code=request.get("municipality_code") if cube != "municipalities" else None,
                financial_year=request.get("financial_year"),
            )
            rows = [row for row in page_payload["data"] if isinstance(row, dict)]
            total = page_payload.get("total_fact_count")
            if rows:
                record_type = "municipality" if cube == "municipalities" else (
                    "audit_opinion" if cube == "audit_opinions" else "financial_fact"
                )
                write_counts = repository.upsert_provider_records(
                    source_id, cube, record_type, rows, run_id,
                    f"{API_ROOT}/cubes/{cube}/facts", source_updated[cube],
                )
                if isinstance(write_counts, dict):
                    records_created += int(write_counts.get("created", 0))
                    records_updated += int(write_counts.get("updated", 0))
                    records_upserted += int(write_counts.get("upserted", len(rows)))
                else:
                    # Compatibility for older repository adapters: persisted
                    # count is known, but insert/update classification is not.
                    records_upserted += int(write_counts)
                records_seen += len(rows)
                dataset_records += len(rows)

            done = not rows or len(rows) < PAGE_SIZE
            if isinstance(total, int) and total >= 0:
                done = (page * PAGE_SIZE) >= total
            if dataset_records >= MAX_SYNC_RECORDS:
                if isinstance(total, int) and total >= 0:
                    is_truncated = total > dataset_records
                else:
                    probe = connector.fetch_facts_page(
                        client, cube, page=page + 1, page_size=1,
                        municipality_code=request.get("municipality_code") if cube != "municipalities" else None,
                        financial_year=request.get("financial_year"),
                    )
                    is_truncated = bool(probe["data"])
                if is_truncated and cube not in truncated:
                    truncated.append(cube)
                done = True

            if done:
                if cube not in processed:
                    processed.append(cube)
                dataset_index += 1
                page = 1
                dataset_records = 0
            else:
                page += 1

            checkpoint = {
                "dataset_index": dataset_index,
                "page": page,
                "dataset_records": dataset_records,
                "records_seen": records_seen,
                "records_upserted": records_upserted,
                "records_created": records_created,
                "records_updated": records_updated,
                "datasets_processed": processed,
                "truncated_datasets": truncated,
                "source_last_updated": source_updated,
            }
            store.update(job_id, worker_id, {
                "checkpoint": checkpoint,
                "progress": {
                    "dataset": cube,
                    "next_page": page,
                    "records_seen": records_seen,
                    "records_persisted": records_upserted,
                    "datasets_completed": processed,
                    "truncated_datasets": truncated,
                },
                "locked_at": _now(),
            })
            pages_processed += 1
            if max_pages is not None and pages_processed >= max_pages and dataset_index < len(plan):
                store.requeue_checkpointed(job_id, worker_id)
                return False

    status = "partial" if truncated else "succeeded"
    repository.finish_run(
        run_id, status=status, records_seen=records_seen,
        records_created=records_created, records_updated=records_updated,
        records_skipped=max(records_seen - records_upserted, 0),
        error_summary="One or more datasets reached the configured record cap." if truncated else None,
    )
    store.update(job_id, worker_id, {
        "status": status,
        "checkpoint": checkpoint,
        "progress": {
            "records_seen": records_seen,
            "records_persisted": records_upserted,
            "datasets_completed": processed,
            "truncated_datasets": truncated,
        },
        "finished_at": _now(),
        "locked_by": None,
        "locked_at": None,
        "last_error": None,
    })
    return True


def run_worker(*, once: bool = False, max_pages_per_run: int = 10) -> None:
    worker_id = f"propertydesk-worker-{uuid.uuid4()}"
    store = IngestionJobStore()
    stopping = threading.Event()

    def stop(*_args):
        stopping.set()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    LOG.info("Ingestion worker started: %s", worker_id)

    while not stopping.is_set():
        try:
            job = store.claim(worker_id)
            if not job:
                if once:
                    break
                stopping.wait(POLL_SECONDS)
                continue
            LOG.info("Claimed ingestion job %s (attempt %s)", job.get("id"), job.get("attempts"))
            try:
                completed = process_job(
                    job, store, worker_id,
                    max_pages=max_pages_per_run if once else None,
                )
                LOG.info("%s ingestion job %s", "Completed" if completed else "Checkpointed", job.get("id"))
            except Exception as exc:  # noqa: BLE001 - job boundary must persist failures
                code = _error_code(exc)
                LOG.exception("Ingestion job %s failed (%s)", job.get("id"), code)
                attempts = int(job.get("attempts", 1))
                if attempts < int(job.get("max_attempts", 5)):
                    store.release_for_retry(
                        str(job["id"]), worker_id, attempts=attempts, error_code=code
                    )
                else:
                    latest_job = store.get(str(job["id"])) or job
                    run_id = latest_job.get("retrieval_run_id")
                    checkpoint = latest_job.get("checkpoint") or {}
                    if run_id:
                        SupabaseConnectorRepository().finish_run(
                            str(run_id), status="failed",
                            records_seen=int(checkpoint.get("records_seen", 0)),
                            records_created=int(checkpoint.get("records_created", 0)),
                            records_updated=int(checkpoint.get("records_updated", 0)),
                            records_skipped=max(
                                int(checkpoint.get("records_seen", 0))
                                - int(checkpoint.get("records_upserted", 0)), 0
                            ),
                            error_summary=f"Ingestion worker failed: {code}.",
                        )
                    store.update(str(job["id"]), worker_id, {
                        "status": "failed", "finished_at": _now(),
                        "locked_by": None, "locked_at": None, "last_error": code,
                    })
            if once:
                break
        except Exception:  # noqa: BLE001 - keep the worker alive after transient queue failures
            LOG.exception("Ingestion queue polling failed")
            if once:
                break
            stopping.wait(POLL_SECONDS)

    LOG.info("Ingestion worker stopped: %s", worker_id)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PropertyDesk Treasury ingestion worker")
    parser.add_argument("--once", action="store_true", help="Process one queued job then exit.")
    parser.add_argument("--max-pages", type=int, default=10)
    args = parser.parse_args()
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    run_worker(once=args.once, max_pages_per_run=max(1, args.max_pages))
