import httpx
import pytest

from app import db
from app.connectors.models import ConnectorResource
from app.connectors.repository import (
    EXISTING_RECORD_LOOKUP_BATCH_SIZE,
    SupabaseConnectorRepository,
)


def make_resource(*, resource_type="map"):
    return ConnectorResource(
        external_id="boundary-1",
        title="Municipal boundaries",
        category="geography",
        resource_type=resource_type,
        source_url="https://data.example.gov.za/boundaries",
        access_classification="free_online_access",
        reuse_permission="unknown",
        download_permitted=False,
        metadata={"provider_id": "boundary-1"},
    )


def response(method, url, payload=None, status=200):
    request = httpx.Request(method, url)
    if status == 204:
        return httpx.Response(status, request=request)
    return httpx.Response(status, json=payload, request=request)


def configure_repository(monkeypatch, handler):
    monkeypatch.setattr(db, "_configuration", lambda: ("https://db.example", "server-key"))
    monkeypatch.setattr(httpx, "request", handler)


def test_runnable_source_policy_requires_approved_status_and_domains(monkeypatch):
    def handler(method, url, **kwargs):
        assert method == "GET"
        assert url.endswith("/pd_sources")
        assert kwargs["params"]["select"] == "status,allowed_domains"
        return response(method, url, [{
            "status": "preview",
            "allowed_domains": ["DATA.EXAMPLE.GOV.ZA."],
        }])

    configure_repository(monkeypatch, handler)
    assert SupabaseConnectorRepository().runnable_source_domains("example") == {
        "data.example.gov.za"
    }


def test_planned_source_has_no_runnable_policy(monkeypatch):
    def handler(method, url, **kwargs):
        return response(method, url, [{
            "status": "planned",
            "allowed_domains": ["data.example.gov.za"],
        }])

    configure_repository(monkeypatch, handler)
    assert SupabaseConnectorRepository().runnable_source_domains("example") is None


def test_missing_source_has_no_runnable_policy(monkeypatch):
    def handler(method, url, **kwargs):
        return response(method, url, [])
    configure_repository(monkeypatch, handler)
    assert SupabaseConnectorRepository().runnable_source_domains("missing") is None


@pytest.mark.parametrize(
    ("resource_type", "expected_document"),
    [("map", False), ("document", True)],
)
def test_upsert_uses_single_atomic_rpc_and_returns_persistence_state(
    monkeypatch, resource_type, expected_document
):
    resource = make_resource(resource_type=resource_type)
    captured = {}

    def handler(method, url, **kwargs):
        captured.update(method=method, url=url, **kwargs)
        return response(method, url, [{
            "resource_id": "resource-1",
            "persistence_state": "unchanged",
        }])

    configure_repository(monkeypatch, handler)
    resource_id, state = SupabaseConnectorRepository().upsert_resource("example", resource)

    assert resource_id == "resource-1"
    assert state == "unchanged"
    assert captured["method"] == "POST"
    assert captured["url"].endswith("/rpc/pd_upsert_connector_resource")
    assert captured["json"]["p_is_document"] is expected_document
    assert captured["json"]["p_source_id"] == "example"
    assert captured["json"]["p_external_id"] == resource.external_id
    assert captured["json"]["p_resource"]["title"] == resource.title
    assert "retrieved_at" not in captured["json"]["p_resource"]


def test_atomic_upsert_rejects_missing_or_invalid_rpc_result(monkeypatch):
    def handler(method, url, **kwargs):
        return response(method, url, [])

    configure_repository(monkeypatch, handler)
    with pytest.raises(db.DatabaseUnavailable, match="atomically persist"):
        SupabaseConnectorRepository().upsert_resource("example", make_resource())


def test_atomic_upsert_rejects_unknown_persistence_state(monkeypatch):
    def handler(method, url, **kwargs):
        return response(method, url, [{
            "resource_id": "resource-1",
            "persistence_state": "created-ish",
        }])

    configure_repository(monkeypatch, handler)
    with pytest.raises(db.DatabaseUnavailable, match="invalid result"):
        SupabaseConnectorRepository().upsert_resource("example", make_resource())


def test_provider_record_batch_upsert_sends_real_payload_and_stable_key(monkeypatch):
    captured = {}
    requests = []

    def handler(method, url, **kwargs):
        requests.append((method, url, kwargs))
        if method == "GET":
            return response(method, url, [], status=200)
        captured.update(method=method, url=url, **kwargs)
        return response(method, url, None, status=204)

    configure_repository(monkeypatch, handler)
    repository = SupabaseConnectorRepository()
    record = {
        "demarcation.code": "ETH",
        "demarcation.label": "eThekwini",
        "financial_year_end.year": 2026,
        "financial_period.period": "01",
        "amount_type.code": "ACT",
        "item.code": "0200",
        "item.label": "Property rates",
        "amount": 123456,
    }
    count = repository.upsert_provider_records(
        "national-treasury-municipal-finance",
        "incexp_v2",
        "financial_fact",
        [record],
        "run-1",
        "https://municipaldata.treasury.gov.za/api/cubes/incexp_v2/facts",
        "2026-06",
    )

    assert count == {"created": 1, "updated": 0, "upserted": 1}
    assert requests[0][0] == "GET"
    assert requests[0][1].endswith("/pd_provider_records")
    assert captured["method"] == "POST"
    assert captured["url"].endswith("/pd_provider_records")
    assert captured["params"]["on_conflict"] == "source_id,dataset,record_key"
    assert captured["headers"]["Prefer"] == "resolution=merge-duplicates,return=minimal"
    payload = captured["json"][0]
    assert payload["municipality_code"] == "ETH"
    assert payload["municipality_name"] == "eThekwini"
    assert payload["financial_year"] == 2026
    assert payload["amount"] == 123456
    assert payload["payload"] == record
    assert payload["source_last_updated"] == "2026-06"


def test_provider_record_lookup_batches_large_key_sets(monkeypatch):
    get_batches = []
    posted_payload = {}

    def handler(method, url, **kwargs):
        if method == "GET":
            key_filter = kwargs["params"]["record_key"]
            batch = key_filter.removeprefix("in.(").removesuffix(")").split(",")
            get_batches.append(batch)
            return response(method, url, [])
        posted_payload["records"] = kwargs["json"]
        return response(method, url, None, status=204)

    configure_repository(monkeypatch, handler)
    records = [
        {
            "municipality.demarcation_code": "ETH",
            "financial_year_end.year": 2026,
            "financial_period.period": str(index),
            "amount_type.code": "ACT",
            "item.code": f"{index:04d}",
            "amount": index,
        }
        for index in range(EXISTING_RECORD_LOOKUP_BATCH_SIZE * 2 + 7)
    ]

    result = SupabaseConnectorRepository().upsert_provider_records(
        "national-treasury-municipal-finance",
        "incexp_v2",
        "financial_fact",
        records,
        "run-2",
        "https://municipaldata.treasury.gov.za/api/cubes/incexp_v2/facts",
    )

    assert [len(batch) for batch in get_batches] == [50, 50, 7]
    assert all(len(batch) <= EXISTING_RECORD_LOOKUP_BATCH_SIZE for batch in get_batches)
    assert len(posted_payload["records"]) == len(records)
    assert result == {"created": len(records), "updated": 0, "upserted": len(records)}


def test_provider_record_key_ignores_changed_amount():
    from app.connectors.repository import _provider_record_key

    first = {
        "demarcation.code": "ETH",
        "financial_year_end.year": 2026,
        "financial_period.period": "01",
        "item.code": "0200",
        "amount_type.code": "ACT",
        "amount": 100,
    }
    revised = {**first, "amount": 200}

    assert _provider_record_key(first) == _provider_record_key(revised)
