import json
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from app.connectors.http import SafeHttpClient, SourceFetchError
from app.connectors.national_treasury import API_ROOT, NationalTreasuryConnector


def client_for(handler):
    def wrapped(request):
        return handler(request)

    return SafeHttpClient(
        {"municipaldata.treasury.gov.za"},
        transport=httpx.MockTransport(wrapped),
    )


def test_discover_catalogue_creates_dataset_resources():
    payload = {
        "status": "ok",
        "data": [
            {"name": "incexp_v2", "label": "Income and Expenditure (v2)",
             "description": "Municipal financial performance."},
            {"name": "municipalities", "label": "Municipalities",
             "description": "Municipal reference details."},
        ],
    }

    def handler(request):
        assert str(request.url) == f"{API_ROOT}/cubes"
        return httpx.Response(200, json=payload)

    with client_for(handler) as client:
        resources = NationalTreasuryConnector().discover(client)

    assert [resource.external_id for resource in resources] == [
        "cube:incexp_v2", "cube:municipalities",
    ]
    assert resources[0].source_url.endswith("/cubes/incexp_v2")
    assert resources[0].metadata["facts_url"].endswith("/cubes/incexp_v2/facts")
    assert resources[0].reuse_permission == "attribution_required"
    assert resources[0].download_permitted is True


def test_discover_rejects_invalid_catalogue_payload():
    def handler(request):
        return httpx.Response(200, json={"status": "error", "data": []})

    with client_for(handler) as client:
        with pytest.raises(SourceFetchError):
            NationalTreasuryConnector().discover(client)


def test_fetch_facts_page_uses_live_municipality_and_year_cuts():
    seen = {}

    def handler(request):
        seen.update(url=str(request.url))
        return httpx.Response(200, json={
            "status": "ok",
            "page": 1,
            "page_size": 1000,
            "total_fact_count": 1,
            "data": [{
                "demarcation.code": "ETH",
                "demarcation.label": "eThekwini",
                "financial_year_end.year": 2026,
                "amount": 123456,
            }],
        })

    with client_for(handler) as client:
        page = NationalTreasuryConnector().fetch_facts_page(
            client, "incexp_v2", municipality_code="ETH", financial_year=2026
        )

    query = parse_qs(urlsplit(seen["url"]).query)
    assert query["pagesize"] == ["1000"]
    assert query["cut"] == ['demarcation.code:"ETH"|financial_year_end.year:2026']
    assert page["data"][0]["demarcation.label"] == "eThekwini"


def test_municipality_facts_use_municipality_dimension():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        return httpx.Response(200, json={"status": "ok", "data": []})

    with client_for(handler) as client:
        NationalTreasuryConnector().fetch_facts_page(
            client, "municipalities", municipality_code="ETH"
        )

    query = parse_qs(urlsplit(seen["url"]).query)
    assert query["cut"] == ['municipality.demarcation_code:"ETH"']


def test_iter_facts_paginates_until_provider_total_is_reached():
    calls = []

    def handler(request):
        query = parse_qs(request.url.query.decode())
        page = int(query["page"][0])
        calls.append(page)
        rows = [{"id": page * 2}, {"id": page * 2 + 1}] if page < 3 else []
        return httpx.Response(200, json={
            "status": "ok",
            "page": page,
            "page_size": 2,
            "total_fact_count": 4,
            "data": rows,
        })

    with client_for(handler) as client:
        rows = list(NationalTreasuryConnector().iter_facts(
            client, "audit_opinions", max_records=10
        ))

    assert len(rows) == 4
    assert calls == [1, 2]


@pytest.mark.parametrize(
    ("cube", "code", "year"),
    [
        ("not-a-cube", None, None),
        ("incexp_v2", "bad code", None),
        ("incexp_v2", None, 1900),
    ],
)
def test_fact_retrieval_rejects_invalid_inputs(cube, code, year):
    with client_for(lambda request: httpx.Response(200, json={"status": "ok", "data": []})) as client:
        with pytest.raises(ValueError):
            NationalTreasuryConnector().fetch_facts_page(
                client, cube, municipality_code=code, financial_year=year
            )


def test_fact_retrieval_rejects_provider_errors():
    with client_for(lambda request: httpx.Response(503, json={})) as client:
        with pytest.raises(SourceFetchError):
            NationalTreasuryConnector().fetch_facts_page(client, "incexp_v2")
