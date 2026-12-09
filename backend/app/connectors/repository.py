from datetime import datetime, timezone
from typing import Any

import httpx

from app import db
from app.connectors.models import ConnectorResource


class SupabaseConnectorRepository:
    """Server-only PostgREST persistence for connector execution."""

    def __init__(self, *, timeout: float = 12.0) -> None:
        self.timeout = timeout

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, str] | None = None,
        payload: dict[str, Any] | None = None,
        prefer: str | None = None,
    ) -> Any:
        base_url, key = db._configuration()
        headers = {
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Accept": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        try:
            response = httpx.request(
                method,
                f"{base_url}/rest/v1/{path}",
                params=params,
                json=payload,
                headers=headers,
                timeout=self.timeout,
                follow_redirects=False,
                trust_env=False,
            )
            response.raise_for_status()
            return response.json() if response.content else None
        except (httpx.HTTPError, ValueError) as exc:
            raise db.DatabaseUnavailable("Connector persistence request failed.") from exc

    def start_run(self, source_id: str) -> str:
        rows = self._request(
            "POST",
            "pd_retrieval_runs",
            payload={"source_id": source_id, "status": "running"},
            prefer="return=representation",
        )
        if not isinstance(rows, list) or not rows or not rows[0].get("id"):
            raise db.DatabaseUnavailable("Could not create connector retrieval run.")
        return str(rows[0]["id"])

    def upsert_resource(self, source_id: str, resource: ConnectorResource) -> tuple[str, bool]:
        existing = self._request(
            "GET",
            "pd_resources",
            params={
                "select": "id",
                "source_id": f"eq.{source_id}",
                "external_id": f"eq.{resource.external_id}",
                "limit": "1",
            },
        )
        was_created = not existing
        payload = {
            "source_id": source_id,
            "external_id": resource.external_id,
            "title": resource.title,
            "description": resource.description,
            "category": resource.category,
            "resource_type": resource.resource_type,
            "source_url": resource.source_url,
            "access_classification": resource.access_classification,
            "access_notes": resource.access_notes,
            "reuse_permission": resource.reuse_permission,
            "download_permitted": resource.download_permitted,
            "verification_status": "preview",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "metadata": resource.metadata,
        }
        rows = self._request(
            "POST",
            "pd_resources",
            params={"on_conflict": "source_id,external_id"},
            payload=payload,
            prefer="resolution=merge-duplicates,return=representation",
        )
        if not isinstance(rows, list) or not rows or not rows[0].get("id"):
            raise db.DatabaseUnavailable("Could not persist connector resource.")
        return str(rows[0]["id"]), was_created

    def record_version(self, resource_id: str, run_id: str, resource: ConnectorResource) -> bool:
        if not resource.content_hash:
            return False
        result = self._request(
            "POST",
            "rpc/pd_record_resource_version",
            payload={
                "p_resource_id": resource_id,
                "p_run_id": run_id,
                "p_content_hash": resource.content_hash,
                "p_source_etag": resource.source_etag,
                "p_source_last_modified": resource.source_last_modified,
            },
        )
        return result is not None

    def finish_run(
        self,
        run_id: str,
        *,
        status: str,
        records_seen: int,
        records_created: int,
        records_updated: int,
        records_skipped: int,
        error_summary: str | None = None,
    ) -> None:
        self._request(
            "PATCH",
            "pd_retrieval_runs",
            params={"id": f"eq.{run_id}"},
            payload={
                "status": status,
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "records_seen": records_seen,
                "records_created": records_created,
                "records_updated": records_updated,
                "records_skipped": records_skipped,
                "error_summary": error_summary,
            },
            prefer="return=minimal",
        )
