import os
import re
from typing import Any

import httpx


class DatabaseUnavailable(RuntimeError):
    """Raised when the server-side database cannot be reached or configured."""


class DatabaseConflict(RuntimeError):
    """Raised when a source identifier already exists in the catalogue."""


def _configuration() -> tuple[str, str]:
    url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()

    if not url or not key:
        raise DatabaseUnavailable("Database is not configured on this server.")
    if not url.startswith("https://"):
        raise DatabaseUnavailable("Database URL must use HTTPS.")

    return url, key


def _get_rows(table: str, params: dict[str, str]) -> tuple[list[dict[str, Any]], str | None]:
    url, key = _configuration()
    try:
        response = httpx.get(
            f"{url}/rest/v1/{table}",
            params=params,
            headers={
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Accept": "application/json",
                "Prefer": "count=exact",
            },
            timeout=12.0,
            follow_redirects=False,
            trust_env=False,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise DatabaseUnavailable("Database request failed.") from exc

    if not isinstance(payload, list):
        raise DatabaseUnavailable("Database returned an unexpected response.")
    return payload, response.headers.get("content-range")


def create_source(source: dict[str, Any]) -> dict[str, Any]:
    """Insert a planned source record; no connector is enabled by this operation."""
    url, key = _configuration()
    try:
        response = httpx.post(
            f"{url}/rest/v1/pd_sources",
            params={
                "select": "source_id,name,category,access_mode,status,last_checked_at,last_verified_at"
            },
            json={**source, "status": "planned"},
            headers={
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Accept": "application/json",
                "Prefer": "return=representation",
            },
            timeout=12.0,
            follow_redirects=False,
            trust_env=False,
        )
        if response.status_code == 409:
            raise DatabaseConflict("Source identifier already exists.")
        response.raise_for_status()
        rows = response.json()
    except DatabaseConflict:
        raise
    except (httpx.HTTPError, ValueError) as exc:
        raise DatabaseUnavailable("Source registration request failed.") from exc

    if not isinstance(rows, list) or not rows or not rows[0].get("source_id"):
        raise DatabaseUnavailable("Database returned an unexpected source registration response.")
    return rows[0]


def list_sources() -> list[dict[str, Any]]:
    rows, _ = _get_rows(
        "pd_sources",
        {
            "select": "source_id,name,category,access_mode,status,last_checked_at,last_verified_at",
            "order": "name.asc",
        },
    )
    return rows


def search_resources(
    query: str | None,
    category: str | None,
    limit: int,
    offset: int,
) -> tuple[list[dict[str, Any]], int]:
    params = {
        "select": (
            "id,source_id,title,description,category,resource_type,source_url,"
            "access_classification,access_notes,reuse_permission,download_permitted,"
            "verification_status,retrieved_at,last_verified_at,metadata"
        ),
        "order": "title.asc",
        "limit": str(limit),
        "offset": str(offset),
    }

    if category:
        params["category"] = f"eq.{category}"

    if query:
        # Restrict the full-text query to plain words; do not pass PostgREST operators.
        clean_query = re.sub(r"[^a-zA-Z0-9\s-]", " ", query)
        clean_query = " ".join(clean_query.split())[:120]
        if clean_query:
            params["search_vector"] = f"plfts.{clean_query}"

    rows, content_range = _get_rows("pd_resources", params)
    total = len(rows)
    if content_range and "/" in content_range:
        try:
            total = int(content_range.rsplit("/", 1)[1])
        except ValueError:
            pass
    return rows, total


def list_provider_records(
    *,
    dataset: str | None = None,
    record_type: str | None = None,
    municipality_code: str | None = None,
    province_name: str | None = None,
    query: str | None = None,
    financial_year: int | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """Read persisted real provider records through the server-only database role."""
    params = {
        "select": (
            "id,source_id,dataset,record_type,municipality_code,municipality_name,"
            "province_name,municipality_category,financial_year,financial_period,"
            "amount_type_code,item_code,item_label,amount,payload,source_url,"
            "source_last_updated,retrieved_at"
        ),
        "order": "municipality_name.asc,financial_year.desc,item_code.asc",
        "limit": str(limit),
        "offset": str(offset),
    }
    if dataset:
        params["dataset"] = f"eq.{dataset}"
    if record_type:
        params["record_type"] = f"eq.{record_type}"
    if municipality_code:
        params["municipality_code"] = f"eq.{municipality_code}"
    if province_name:
        params["province_name"] = f"eq.{province_name}"
    if financial_year is not None:
        params["financial_year"] = f"eq.{financial_year}"
    if query:
        clean_query = re.sub(r"[^a-zA-Z0-9\\s-]", " ", query)
        clean_query = " ".join(clean_query.split())[:120]
        if clean_query:
            params["municipality_name"] = f"ilike.*{clean_query}*"

    rows, content_range = _get_rows("pd_provider_records", params)
    total = len(rows)
    if content_range and "/" in content_range:
        try:
            total = int(content_range.rsplit("/", 1)[1])
        except ValueError:
            pass
    return rows, total
