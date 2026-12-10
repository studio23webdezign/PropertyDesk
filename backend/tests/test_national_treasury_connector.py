import json

import httpx
import pytest

from app.connectors.http import SafeHttpClient, SourceFetchError
from app.connectors.national_treasury import API_ROOT, NationalTreasuryConnector


def client_for(payload, status_code=200):
    def handler(request):
        assert str(request.url) == f"{API_ROOT}/cubes"
        return httpx.Response(status_code, json=payload)

    return SafeHttpClient(
        {"municipaldata.treasury.gov.za"},
        transport=httpx.MockTransport(handler),
    )


def test_discover_catalogue_creates_dataset_resources():
    payload = {
        "status": "ok",
        "data": [
            {
                "name": "incexp_v2",
                "label": "Income and Expenditure (v2)",
                "description": "Municipal financial performance.",
            },
            {
                "name": "municipalities",
                "label": "Municipalities",
                "description": "Municipal reference details.",
            },
        ],
    }
    connector = NationalTreasuryConnector()
    with client_for(payload) as client:
        resources = connector.discover(client)

    assert [resource.external_id for resource in resources] == [
        "cube:incexp_v2",
        "cube:municipalities",
    ]
    assert resources[0].source_url.endswith("/cubes/incexp_v2")
    assert resources[0].metadata["facts_url"].endswith("/cubes/incexp_v2/facts")
    assert resources[0].reuse_permission == "attribution_required"
    assert resources[0].download_permitted is True


def test_discover_rejects_invalid_catalogue_payload():
    with client_for({"status": "error", "data": []}) as client:
        with pytest.raises(SourceFetchError):
            NationalTreasuryConnector().discover(client)


def test_discover_ignores_invalid_and_duplicate_cube_names():
    payload = {
        "status": "ok",
        "data": [
            {"name": "incexp_v2", "label": "Income and Expenditure"},
            {"name": "incexp_v2", "label": "Duplicate"},
            {"name": "../other-host", "label": "Unsafe"},
            {"name": 123, "label": "Invalid"},
        ],
    }
    with client_for(payload) as client:
        resources = NationalTreasuryConnector().discover(client)

    assert len(resources) == 1
    assert resources[0].external_id == "cube:incexp_v2"


def test_discover_rejects_http_errors():
    with client_for({}, status_code=503) as client:
        with pytest.raises(SourceFetchError):
            NationalTreasuryConnector().discover(client)
