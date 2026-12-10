import httpx
import pytest

from app import db
from app.connectors.models import ConnectorResource
from app.connectors.repository import SupabaseConnectorRepository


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
