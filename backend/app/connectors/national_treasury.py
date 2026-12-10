"""National Treasury Municipal Finance API connector.

Discovers the live cube catalogue and retrieves genuine provider facts. The
fact API is paginated and bounded per sync so an admin request cannot download
an unbounded national dataset in one request.
"""
import json
import re
from collections.abc import Iterator, Sequence
from urllib.parse import quote, urlencode

from app.connectors.http import SafeHttpClient, SourceFetchError
from app.connectors.models import ConnectorResource
from app.schemas import SourceSummary

API_ROOT = "https://municipaldata.treasury.gov.za/api"
API_HOST = "municipaldata.treasury.gov.za"
TERMS_URL = "https://municipalmoney.gov.za/terms"
API_DOCS_URL = "https://municipaldata.treasury.gov.za/docs"
ALLOWED_FACT_CUBES = frozenset({
    "municipalities",
    "incexp_v2",
    "capital_v2",
    "financial_position_v2",
    "repmaint_v2",
    "grants_v2",
    "audit_opinions",
    "uifwexp",
})
MAX_PAGE_SIZE = 1000
MAX_SYNC_RECORDS = 100000


class NationalTreasuryConnector:
    """Discover datasets and retrieve real facts from National Treasury."""

    def describe(self) -> SourceSummary:
        return SourceSummary(
            source_id="national-treasury-municipal-finance",
            name="National Treasury — Municipal Finance Data",
            category="municipal_finance",
            access_mode="official_api",
            status="preview",
        )

    @staticmethod
    def _json_response(client: SafeHttpClient, url: str) -> dict:
        response = client.get(url)
        if response.status_code != 200:
            raise SourceFetchError("National Treasury API returned an unexpected status.")
        try:
            payload = json.loads(response.content)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SourceFetchError("National Treasury API returned invalid JSON.") from exc
        if not isinstance(payload, dict) or payload.get("status") != "ok":
            raise SourceFetchError("National Treasury API response was not successful.")
        return payload

    def discover(self, client: SafeHttpClient) -> Sequence[ConnectorResource]:
        payload = self._json_response(client, f"{API_ROOT}/cubes")
        cubes = payload.get("data")
        if not isinstance(cubes, list) or len(cubes) > 200:
            raise SourceFetchError("National Treasury API catalogue has an invalid dataset list.")

        resources: list[ConnectorResource] = []
        seen: set[str] = set()
        for cube in cubes:
            if not isinstance(cube, dict):
                continue
            name, label = cube.get("name"), cube.get("label")
            if not isinstance(name, str) or not isinstance(label, str):
                continue
            if not re.fullmatch(r"[a-z][a-z0-9_]{1,79}", name) or name in seen:
                continue
            seen.add(name)
            dataset_url = f"{API_ROOT}/cubes/{quote(name, safe='_')}"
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
                        "National Treasury JSON API. Credit National Treasury and display "
                        "the source reporting period and retrieval date."
                    ),
                    metadata={
                        "provider": "National Treasury",
                        "cube": name,
                        "api_model_url": f"{dataset_url}/model",
                        "facts_url": f"{dataset_url}/facts",
                        "aggregate_url": f"{dataset_url}/aggregate",
                        "api_docs_url": API_DOCS_URL,
                        "terms_url": TERMS_URL,
                        "discovery_mode": "live_catalogue",
                    },
                )
            )
        return resources

    def fetch_cube_model(self, client: SafeHttpClient, cube: str) -> dict:
        if cube not in ALLOWED_FACT_CUBES:
            raise ValueError("This Treasury cube is not enabled for retrieval.")
        payload = self._json_response(client, f"{API_ROOT}/cubes/{cube}/model")
        model = payload.get("model")
        if not isinstance(model, dict):
            raise SourceFetchError("National Treasury returned an invalid cube model.")
        return model

    def fetch_facts_page(
        self,
        client: SafeHttpClient,
        cube: str,
        *,
        page: int = 1,
        page_size: int = MAX_PAGE_SIZE,
        municipality_code: str | None = None,
        financial_year: int | None = None,
    ) -> dict:
        if cube not in ALLOWED_FACT_CUBES:
            raise ValueError("This Treasury cube is not enabled for fact retrieval.")
        if page < 1 or page_size < 1 or page_size > MAX_PAGE_SIZE:
            raise ValueError("Invalid Treasury pagination values.")
        cuts: list[str] = []
        if municipality_code is not None:
            if not re.fullmatch(r"[A-Z0-9]{2,8}", municipality_code):
                raise ValueError("Municipality code must be a valid Treasury demarcation code.")
            dimension = "municipality.demarcation_code" if cube == "municipalities" else "demarcation.code"
            cuts.append(f'{dimension}:"{municipality_code}"')
        if financial_year is not None:
            if financial_year < 2000 or financial_year > 2100:
                raise ValueError("Financial year is outside the supported range.")
            cuts.append(f"financial_year_end.year:{financial_year}")
        params = {"page": str(page), "pagesize": str(page_size)}
        if cuts:
            params["cut"] = "|".join(cuts)
        url = f"{API_ROOT}/cubes/{cube}/facts?{urlencode(params)}"
        payload = self._json_response(client, url)
        rows = payload.get("data")
        if not isinstance(rows, list):
            raise SourceFetchError("National Treasury facts response has no data array.")
        return payload

    def iter_facts(
        self,
        client: SafeHttpClient,
        cube: str,
        *,
        municipality_code: str | None = None,
        financial_year: int | None = None,
        max_records: int = MAX_SYNC_RECORDS,
        stats: dict | None = None,
    ) -> Iterator[dict]:
        """Yield paginated facts and report whether the safety cap truncated them."""
        if max_records < 1 or max_records > MAX_SYNC_RECORDS:
            raise ValueError("Requested sync record limit is invalid.")
        report = stats if stats is not None else {}
        report.update(total_fact_count=None, records_yielded=0, truncated=False)
        page = 1
        yielded = 0
        while yielded < max_records:
            payload = self.fetch_facts_page(
                client,
                cube,
                page=page,
                page_size=min(MAX_PAGE_SIZE, max_records - yielded),
                municipality_code=municipality_code,
                financial_year=financial_year,
            )
            rows = payload["data"]
            total = payload.get("total_fact_count")
            if isinstance(total, int) and total >= 0:
                report["total_fact_count"] = total
            for row in rows:
                if isinstance(row, dict):
                    yield row
                    yielded += 1
                    report["records_yielded"] = yielded
                    if yielded >= max_records:
                        break
            if yielded >= max_records:
                if isinstance(total, int) and total >= 0:
                    report["truncated"] = total > yielded
                else:
                    probe = self.fetch_facts_page(
                        client, cube, page=page + 1, page_size=1,
                        municipality_code=municipality_code,
                        financial_year=financial_year,
                    )
                    report["truncated"] = bool(probe["data"])
                return
            page_size = payload.get("page_size", len(rows))
            if not rows or (isinstance(total, int) and page * page_size >= total):
                return
            page += 1
