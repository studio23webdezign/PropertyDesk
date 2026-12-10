"""CKAN catalogue discovery for the Durban EDGE open-data portal.

This connector catalogs datasets and their downloadable resource URLs. It does
not fetch file bodies; file ingestion is a separate, bounded worker operation.
"""
import json
from collections.abc import Sequence
from urllib.parse import urlencode, urlsplit

from app.connectors.http import SafeHttpClient, SourceFetchError
from app.connectors.models import ConnectorResource
from app.schemas import SourceSummary

EDGE_HOST = "datasets.edge.durban"
EDGE_CKAN_BASE = "https://datasets.edge.durban"
MAX_PACKAGES = 100
MAX_RESOURCES = 500
MAX_RESPONSE_BYTES = 5_000_000


def _category(package: dict) -> str:
    text = " ".join([
        str(package.get("title") or ""),
        str(package.get("notes") or ""),
        " ".join(str(tag.get("name") or "") for tag in package.get("tags", []) if isinstance(tag, dict)),
    ]).casefold()
    if any(x in text for x in ("building plan", "property", "rental", "valuation", "land use", "zoning")):
        return "property"
    if any(x in text for x in ("ward", "boundary", "map", "spatial", "gis")):
        return "geography"
    if any(x in text for x in ("electricity", "water", "traffic", "transport", "infrastructure")):
        return "infrastructure"
    if any(x in text for x in ("flood", "coastal", "environment", "rainfall")):
        return "environment"
    return "municipal_data"


class DurbanEdgeCKANConnector:
    source_id = "ethekwini-edge-open-data"
    allowed_hosts = {EDGE_HOST}

    def describe(self) -> SourceSummary:
        return SourceSummary(
            source_id=self.source_id,
            name="Durban EDGE Open Data Portal",
            category="municipal_open_data",
            access_mode="official_api",
            status="preview",
        )

    def discover(self, client: SafeHttpClient) -> Sequence[ConnectorResource]:
        query = urlencode({"q": "*:*", "rows": str(MAX_PACKAGES), "start": "0"})
        url = f"{EDGE_CKAN_BASE}/api/3/action/package_search?{query}"
        response = client.get(url)
        if response.status_code != 200:
            raise SourceFetchError("EDGE CKAN API returned an unexpected status.")
        try:
            payload = json.loads(response.content)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SourceFetchError("EDGE CKAN API returned invalid JSON.") from exc
        if not isinstance(payload, dict) or payload.get("success") is not True:
            raise SourceFetchError("EDGE CKAN package search failed.")
        result = payload.get("result")
        packages = result.get("results") if isinstance(result, dict) else None
        count = result.get("count") if isinstance(result, dict) else None
        if not isinstance(packages, list) or len(packages) > MAX_PACKAGES:
            raise SourceFetchError("EDGE CKAN package catalogue is missing or exceeds its limit.")
        if isinstance(count, int) and count > MAX_PACKAGES:
            # Current portal catalogue is small; fail closed rather than silently
            # cataloguing only the first page.
            raise SourceFetchError("EDGE CKAN catalogue exceeds one-page discovery limit.")

        resources: list[ConnectorResource] = []
        for package in packages:
            if not isinstance(package, dict):
                continue
            package_id = package.get("id")
            package_name = package.get("name")
            title = package.get("title")
            if not all(isinstance(v, str) and v.strip() for v in (package_id, package_name, title)):
                continue
            package_resources = package.get("resources", [])
            if not isinstance(package_resources, list):
                package_resources = []
            base_metadata = {
                "provider": "eThekwini Municipality / Durban EDGE",
                "protocol": "CKAN Action API",
                "package_id": package_id,
                "package_name": package_name,
                "package_url": f"{EDGE_CKAN_BASE}/dataset/{package_name}",
                "license_id": package.get("license_id"),
                "license_title": package.get("license_title"),
                "is_open": package.get("is_open"),
                "metadata_created": package.get("metadata_created"),
                "metadata_modified": package.get("metadata_modified"),
                "organization": package.get("organization"),
                "tags": package.get("tags", []),
                "resource_count": len(package_resources),
            }
            category = _category(package)
            if not package_resources:
                resources.append(ConnectorResource(
                    external_id=f"package:{package_id}",
                    title=title.strip(),
                    category=category,
                    resource_type="dataset",
                    source_url=base_metadata["package_url"],
                    access_classification="free_online_access",
                    reuse_permission="unknown",
                    download_permitted=False,
                    description=(package.get("notes") or "")[:4000] or None,
                    access_notes="Dataset catalogue entry discovered; no file body downloaded.",
                    metadata={**base_metadata, "file_downloaded": False},
                ))
                continue

            for item in package_resources:
                if not isinstance(item, dict):
                    continue
                resource_id = item.get("id")
                resource_url = item.get("url")
                if not isinstance(resource_id, str) or not resource_id.strip():
                    continue
                if not isinstance(resource_url, str) or not resource_url.strip():
                    continue
                parsed = urlsplit(resource_url)
                if parsed.scheme != "https" or parsed.hostname != EDGE_HOST:
                    # Do not follow off-domain links without a separately
                    # registered and allow-listed provider.
                    continue
                resource_name = item.get("name") or item.get("description") or title
                resources.append(ConnectorResource(
                    external_id=f"resource:{resource_id}",
                    title=f"{title.strip()} — {str(resource_name).strip()}"[:500],
                    category=category,
                    resource_type="document",
                    source_url=resource_url,
                    access_classification="free_online_access",
                    reuse_permission="unknown",
                    download_permitted=False,
                    description=(item.get("description") or package.get("notes") or "")[:4000] or None,
                    access_notes="Download URL discovered. File retrieval and content ingestion are a separate worker step.",
                    metadata={
                        **base_metadata,
                        "resource_id": resource_id,
                        "resource_name": resource_name,
                        "format": item.get("format"),
                        "mimetype": item.get("mimetype"),
                        "size": item.get("size"),
                        "created": item.get("created"),
                        "last_modified": item.get("last_modified"),
                        "datastore_active": item.get("datastore_active"),
                        "file_downloaded": False,
                        "download_url": resource_url,
                    },
                ))
                if len(resources) > MAX_RESOURCES:
                    raise SourceFetchError("EDGE resource catalogue exceeds its configured limit.")
        return resources
