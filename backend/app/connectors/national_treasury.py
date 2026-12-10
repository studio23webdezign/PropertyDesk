"""National Treasury Municipal Finance API catalogue connector.

This connector discovers dataset metadata only. Fact-level query endpoints are
recorded as links for later scoped query services; it does not bulk-download
or persist millions of financial facts during catalogue discovery.
"""
import json
from collections.abc import Sequence
from urllib.parse import quote

from app.connectors.http import SafeHttpClient, SourceFetchError
from app.connectors.models import ConnectorResource
from app.schemas import SourceSummary

API_ROOT = "https://municipaldata.treasury.gov.za/api"
API_HOST = "municipaldata.treasury.gov.za"
TERMS_URL = "https://municipalmoney.gov.za/terms"
API_DOCS_URL = "https://municipaldata.treasury.gov.za/docs"


class NationalTreasuryConnector:
    """Discover National Treasury municipal-finance datasets."""

    def describe(self) -> SourceSummary:
        return SourceSummary(
            source_id="national-treasury-municipal-finance",
            name="National Treasury — Municipal Finance Data",
            category="municipal_finance",
            access_mode="official_api",
            status="preview",
        )

    def discover(self, client: SafeHttpClient) -> Sequence[ConnectorResource]:
        response = client.get(f"{API_ROOT}/cubes")
        if response.status_code != 200:
            raise SourceFetchError("National Treasury API returned an unexpected status.")

        try:
            payload = json.loads(response.content)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SourceFetchError("National Treasury API returned invalid JSON.") from exc

        if not isinstance(payload, dict) or payload.get("status") != "ok":
            raise SourceFetchError("National Treasury API catalogue response was not successful.")

        cubes = payload.get("data")
        if not isinstance(cubes, list) or len(cubes) > 200:
            raise SourceFetchError("National Treasury API catalogue has an invalid dataset list.")

        resources: list[ConnectorResource] = []
        seen: set[str] = set()
        for cube in cubes:
            if not isinstance(cube, dict):
                continue
            name = cube.get("name")
            label = cube.get("label")
            if not isinstance(name, str) or not isinstance(label, str):
                continue
            if not name.replace("_", "").isalnum() or len(name) > 80 or name in seen:
                continue
            seen.add(name)
            encoded_name = quote(name, safe="_")
            dataset_url = f"{API_ROOT}/cubes/{encoded_name}"
            description = cube.get("description")
            resources.append(
                ConnectorResource(
                    external_id=f"cube:{name}",
                    title=label,
                    category="municipal_finance",
                    resource_type="dataset",
                    source_url=dataset_url,
                    access_classification="free_online_access",
                    reuse_permission="attribution_required",
                    download_permitted=True,
                    description=description if isinstance(description, str) else None,
                    access_notes=(
                        "National Treasury JSON API. Credit National Treasury and the "
                        "publication/update date. Dataset completeness depends on municipal submissions."
                    ),
                    metadata={
                        "provider": "National Treasury",
                        "cube": name,
                        "api_model_url": f"{dataset_url}/model",
                        "facts_url": f"{dataset_url}/facts",
                        "aggregate_url": f"{dataset_url}/aggregate",
                        "api_docs_url": API_DOCS_URL,
                        "terms_url": TERMS_URL,
                        "update_cycle": "quarterly",
                        "discovery_mode": "catalogue_metadata",
                    },
                )
            )
        return resources
