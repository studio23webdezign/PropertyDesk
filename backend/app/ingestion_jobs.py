"""Postgres-backed durable ingestion job storage."""
from typing import Any

import httpx

from app import db


class IngestionJobStore:
    """Server-only access to the durable Postgres ingestion queue."""

    def __init__(self, *, timeout: float = 12.0) -> None:
        self.timeout = timeout

    def _request(self, method: str, path: str, *, params=None, payload=None):
        base_url, key = db._configuration()
        try:
            response = httpx.request(
                method,
                f"{base_url}/rest/v1/{path}",
                params=params,
                json=payload,
                headers={
                    "apikey": key,
                    "Authorization": f"Bearer {key}",
                    "Accept": "application/json",
                    "Prefer": "return=representation",
                },
                timeout=self.timeout,
                follow_redirects=False,
                trust_env=False,
            )
            response.raise_for_status()
            return response.json() if response.content else None
        except (httpx.HTTPError, ValueError) as exc:
            raise db.DatabaseUnavailable("Ingestion job storage request failed.") from exc

    def enqueue(self, source_id: str, run_id: str, request_payload: dict[str, Any]) -> dict:
        rows = self._request(
            "POST",
            "pd_ingestion_jobs",
            payload={
                "source_id": source_id,
                "retrieval_run_id": run_id,
                "job_type": "national_treasury_sync",
                "request_payload": request_payload,
                "status": "queued",
            },
        )
        if not isinstance(rows, list) or not rows or not rows[0].get("id"):
            raise db.DatabaseUnavailable("Could not enqueue ingestion job.")
        return rows[0]

    def get(self, job_id: str) -> dict | None:
        rows = self._request(
            "GET",
            "pd_ingestion_jobs",
            params={
                "select": "id,source_id,retrieval_run_id,status,progress,last_error,attempts,created_at,updated_at,finished_at",
                "id": f"eq.{job_id}",
                "limit": "1",
            },
        )
        return rows[0] if isinstance(rows, list) and rows else None

    def claim(self, worker_id: str, lease_seconds: int = 180) -> dict | None:
        rows = self._request(
            "POST",
            "rpc/pd_claim_ingestion_job",
            payload={"p_worker_id": worker_id, "p_lease_seconds": lease_seconds},
        )
        return rows[0] if isinstance(rows, list) and rows else None

    def update(self, job_id: str, worker_id: str, changes: dict[str, Any]) -> None:
        params = {"id": f"eq.{job_id}", "locked_by": f"eq.{worker_id}"}
        rows = self._request("PATCH", "pd_ingestion_jobs", params=params, payload=changes)
        if not isinstance(rows, list) or not rows:
            raise db.DatabaseUnavailable("Ingestion job lease was lost before checkpoint update.")

    def release_for_retry(self, job_id: str, worker_id: str, *, attempts: int, error_code: str) -> None:
        delay = min(30 * (2 ** max(attempts - 1, 0)), 900)
        self.update(job_id, worker_id, {
            "status": "queued",
            "available_at": f"{__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat()}",
            "locked_by": None,
            "locked_at": None,
            "last_error": error_code[:120],
        })
        # Set the retry delay separately so the lease-clearing update remains simple.
        base_url, key = db._configuration()
        try:
            httpx.patch(
                f"{base_url}/rest/v1/pd_ingestion_jobs",
                params={"id": f"eq.{job_id}"},
                json={"available_at": f"now() + interval '{delay} seconds'"},
                headers={"apikey": key, "Authorization": f"Bearer {key}", "Prefer": "return=minimal"},
                timeout=self.timeout,
                follow_redirects=False,
                trust_env=False,
            ).raise_for_status()
        except httpx.HTTPError as exc:
            raise db.DatabaseUnavailable("Could not schedule ingestion retry.") from exc
