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

    def runnable_source_domains(self, source_id: str) -> set[str] | None:
        # Read status and host policy together so a status change cannot race a
        # second catalogue lookup between approval and connector execution.
        rows = self._request(
            "GET",
            "pd_sources",
            params={
                "select": "status,allowed_domains",
                "source_id": f"eq.{source_id}",
                "limit": "1",
            },
        )
        if not isinstance(rows, list) or not rows:
            return None
        source = rows[0]
        if source.get("status") not in {"preview", "active"}:
            return None
        domains = source.get("allowed_domains")
        if not isinstance(domains, list):
            return None
        normalized = {
            domain.strip().lower().rstrip(".")
            for domain in domains
            if isinstance(domain, str) and domain.strip()
        }
        return normalized or None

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

    @staticmethod
    def _resource_payload(resource: ConnectorResource) -> dict[str, Any]:
        return {
            "title": resource.title,
            "description": resource.description,
            "category": resource.category,
            "resource_type": resource.resource_type,
            "source_url": resource.source_url,
            "access_classification": resource.access_classification,
            "access_notes": resource.access_notes,
            "reuse_permission": resource.reuse_permission,
            "download_permitted": resource.download_permitted,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "metadata": resource.metadata,
        }

    def upsert_resource(
        self, source_id: str, resource: ConnectorResource
    ) -> tuple[str, str]:
        existing_rows = self._request(
            "GET",
            "pd_resources",
            params={
                "select": (
                    "id,title,description,category,resource_type,source_url,"
                    "access_classification,access_notes,reuse_permission,"
                    "download_permitted,metadata"
                ),
                "source_id": f"eq.{source_id}",
                "external_id": f"eq.{resource.external_id}",
                "limit": "1",
            },
        )
        payload = self._resource_payload(resource)
        existing = existing_rows[0] if isinstance(existing_rows, list) and existing_rows else None

        if existing:
            resource_id = str(existing["id"])
            changed = any(
                existing.get(key) != value
                for key, value in payload.items()
                if key != "retrieved_at"
            )
            if changed:
                self._request(
                    "PATCH",
                    "pd_resources",
                    params={"id": f"eq.{resource_id}"},
                    payload=payload,
                    prefer="return=minimal",
                )
                state = "updated"
            else:
                # Refresh retrieval time without downgrading verification or creating a false update.
                self._request(
                    "PATCH",
                    "pd_resources",
                    params={"id": f"eq.{resource_id}"},
                    payload={"retrieved_at": payload["retrieved_at"]},
                    prefer="return=minimal",
                )
                state = "unchanged"
        else:
            insert_payload = {
                **payload,
                "source_id": source_id,
                "external_id": resource.external_id,
                # The database default marks new rows as preview. Omitting this field
                # prevents a conflict update from downgrading an existing verified row.
            }
            rows = self._request(
                "POST",
                "pd_resources",
                params={"on_conflict": "source_id,external_id"},
                payload=insert_payload,
                prefer="resolution=merge-duplicates,return=representation",
            )
            if not isinstance(rows, list) or not rows or not rows[0].get("id"):
                raise db.DatabaseUnavailable("Could not persist connector resource.")
            resource_id = str(rows[0]["id"])
            state = "created"

        if resource.resource_type == "document":
            self._upsert_document(resource_id, resource, payload["retrieved_at"])

        return resource_id, state

    def _upsert_document(
        self, resource_id: str, resource: ConnectorResource, retrieved_at: str
    ) -> None:
        # pd_documents is intentionally one-to-many: a resource may expose multiple
        # documents. Match by both parent resource and canonical document URL.
        existing = self._request(
            "GET",
            "pd_documents",
            params={
                "select": "id",
                "resource_id": f"eq.{resource_id}",
                "document_url": f"eq.{resource.source_url}",
                "limit": "1",
            },
        )
        payload = {
            "title": resource.title,
            "document_url": resource.source_url,
            "access_classification": resource.access_classification,
            "reuse_permission": resource.reuse_permission,
            "download_permitted": resource.download_permitted,
            "retrieved_at": retrieved_at,
        }
        if isinstance(existing, list) and existing:
            self._request(
                "PATCH",
                "pd_documents",
                params={"id": f"eq.{existing[0]['id']}"},
                payload=payload,
                prefer="return=minimal",
            )
        else:
            self._request(
                "POST",
                "pd_documents",
                payload={"resource_id": resource_id, **payload},
                prefer="return=minimal",
            )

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
