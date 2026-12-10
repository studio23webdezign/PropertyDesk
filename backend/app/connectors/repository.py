from datetime import datetime, timezone
from typing import Any

import httpx

from app import db
from app.connectors.models import ConnectorResource


EXISTING_RECORD_LOOKUP_BATCH_SIZE = 50


def _provider_record_key(record: dict[str, Any]) -> str:
    import hashlib
    import json

    dimensions = {
        key: value
        for key, value in record.items()
        if key.endswith(".code")
        or key in {
            "municipality.demarcation_code",
            "financial_year_end.year",
            "financial_period.period",
            "period_length.length",
        }
    }
    stable_value = dimensions if dimensions else record
    canonical = json.dumps(
        stable_value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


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
        # One PostgreSQL RPC makes resource and document metadata atomic and
        # serialises concurrent writers for the same source/external identifier.
        payload = self._resource_payload(resource)
        payload.pop("retrieved_at", None)  # The database owns retrieval timestamps.
        rows = self._request(
            "POST",
            "rpc/pd_upsert_connector_resource",
            payload={
                "p_source_id": source_id,
                "p_external_id": resource.external_id,
                "p_resource": payload,
                "p_is_document": resource.resource_type == "document",
            },
        )
        if not isinstance(rows, list) or not rows:
            raise db.DatabaseUnavailable("Could not atomically persist connector resource.")
        result = rows[0]
        if not result.get("resource_id") or result.get("persistence_state") not in {
            "created", "updated", "unchanged"
        }:
            raise db.DatabaseUnavailable("Connector persistence returned an invalid result.")
        return str(result["resource_id"]), str(result["persistence_state"])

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


    def upsert_provider_record(
        self,
        source_id: str,
        dataset: str,
        record_type: str,
        record: dict[str, Any],
        run_id: str,
        source_url: str,
        source_last_updated: str | None = None,
    ) -> None:
        record_key = _provider_record_key(record)

        def pick(*keys):
            for key in keys:
                value = record.get(key)
                if value is not None:
                    return value
            return None

        municipality_code = pick("municipality.demarcation_code", "demarcation.code")
        municipality_name = pick("municipality.name", "demarcation.label")
        province_name = pick("municipality.province_name")
        municipality_category = pick("municipality.category")
        financial_year = pick("financial_year_end.year")
        financial_period = pick("financial_period.period")
        amount_type_code = pick("amount_type.code")
        item_code = pick("item.code", "incexp.code", "capital.code")
        item_label = pick("item.label", "incexp.label", "capital.label")
        amount = pick("amount", "amount.sum")

        payload = {
            "source_id": source_id,
            "dataset": dataset,
            "record_key": record_key,
            "record_type": record_type,
            "municipality_code": municipality_code,
            "municipality_name": municipality_name,
            "province_name": province_name,
            "municipality_category": municipality_category,
            "financial_year": financial_year,
            "financial_period": str(financial_period) if financial_period is not None else None,
            "amount_type_code": amount_type_code,
            "item_code": item_code,
            "item_label": item_label,
            "amount": amount,
            "payload": record,
            "source_url": source_url,
            "source_last_updated": source_last_updated,
            "retrieval_run_id": run_id,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
        }
        self._request(
            "POST",
            "pd_provider_records",
            params={"on_conflict": "source_id,dataset,record_key"},
            payload=payload,
            prefer="resolution=merge-duplicates,return=minimal",
        )


    def upsert_provider_records(
        self,
        source_id: str,
        dataset: str,
        record_type: str,
        records: list[dict[str, Any]],
        run_id: str,
        source_url: str,
        source_last_updated: str | None = None,
    ) -> int:
        if not records:
            return 0

        payloads = []
        for record in records:
            record_key = _provider_record_key(record)

            def pick(*keys):
                for key in keys:
                    value = record.get(key)
                    if value is not None:
                        return value
                return None

            municipality_code = pick("municipality.demarcation_code", "demarcation.code")
            municipality_name = pick("municipality.name", "demarcation.label")
            province_name = pick("municipality.province_name")
            municipality_category = pick("municipality.category")
            financial_year = pick("financial_year_end.year")
            financial_period = pick("financial_period.period")
            amount_type_code = pick("amount_type.code")
            item_code = pick("item.code", "incexp.code", "capital.code")
            item_label = pick("item.label", "incexp.label", "capital.label")
            amount = pick("amount", "amount.sum")
            payloads.append({
                "source_id": source_id,
                "dataset": dataset,
                "record_key": record_key,
                "record_type": record_type,
                "municipality_code": municipality_code,
                "municipality_name": municipality_name,
                "province_name": province_name,
                "municipality_category": municipality_category,
                "financial_year": financial_year,
                "financial_period": str(financial_period) if financial_period is not None else None,
                "amount_type_code": amount_type_code,
                "item_code": item_code,
                "item_label": item_label,
                "amount": amount,
                "payload": record,
                "source_url": source_url,
                "source_last_updated": source_last_updated,
                "retrieval_run_id": run_id,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
            })

        # Classify against the current key set before the idempotent upsert.
        # Keep each PostgREST URL small: 500 keys can exceed proxy URL limits.
        # The ingestion worker serializes queue execution, avoiding competing
        # worker batches racing this snapshot during normal scheduled operation.
        keys = [item["record_key"] for item in payloads]
        existing_keys: set[str] = set()
        for start in range(0, len(keys), EXISTING_RECORD_LOOKUP_BATCH_SIZE):
            key_batch = keys[start:start + EXISTING_RECORD_LOOKUP_BATCH_SIZE]
            existing_rows = self._request(
                "GET",
                "pd_provider_records",
                params={
                    "select": "record_key",
                    "source_id": f"eq.{source_id}",
                    "dataset": f"eq.{dataset}",
                    "record_key": "in.(" + ",".join(key_batch) + ")",
                    "limit": str(len(key_batch)),
                },
            )
            if isinstance(existing_rows, list):
                existing_keys.update(
                    row["record_key"]
                    for row in existing_rows
                    if isinstance(row, dict) and isinstance(row.get("record_key"), str)
                )

        self._request(
            "POST",
            "pd_provider_records",
            params={"on_conflict": "source_id,dataset,record_key"},
            payload=payloads,
            prefer="resolution=merge-duplicates,return=minimal",
        )
        updated = len(existing_keys)
        return {
            "created": len(payloads) - updated,
            "updated": updated,
            "upserted": len(payloads),
        }
