from fastapi.testclient import TestClient

from app import db
from app.db import DatabaseUnavailable
from app.main import app

client = TestClient(app)


def test_health_endpoint_returns_service_identity():
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "propertydesk-api",
        "api_version": "v1",
    }


def test_sources_endpoint_returns_persisted_source_records(monkeypatch):
    monkeypatch.setattr(
        db,
        "list_sources",
        lambda: [{
            "source_id": "govza",
            "name": "South African Government",
            "category": "government",
            "access_mode": "public_web",
            "status": "preview",
            "last_checked_at": None,
            "last_verified_at": None,
        }],
    )

    response = client.get("/api/v1/sources")

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["items"][0]["source_id"] == "govza"


def test_resources_endpoint_passes_search_filters_and_pagination(monkeypatch):
    captured = {}

    def fake_search(query, category, limit, offset):
        captured.update(query=query, category=category, limit=limit, offset=offset)
        return [], 0

    monkeypatch.setattr(db, "search_resources", fake_search)

    response = client.get(
        "/api/v1/resources",
        params={"q": "sectional titles", "category": "Legislation", "limit": 10, "offset": 20},
    )

    assert response.status_code == 200
    assert response.json() == {"items": [], "count": 0, "limit": 10, "offset": 20}
    assert captured == {
        "query": "sectional titles",
        "category": "Legislation",
        "limit": 10,
        "offset": 20,
    }


def test_database_unavailable_returns_safe_503(monkeypatch):
    def unavailable():
        raise DatabaseUnavailable("internal connection details should not leak")

    monkeypatch.setattr(db, "list_sources", unavailable)

    response = client.get("/api/v1/sources")

    assert response.status_code == 503
    assert "internal connection details" not in response.text


def test_resource_search_rejects_invalid_pagination():
    response = client.get("/api/v1/resources?limit=1000")

    assert response.status_code == 422


def test_municipality_endpoint_reads_only_persisted_treasury_records(monkeypatch):
    captured = {}

    def fake_list(**kwargs):
        captured.update(kwargs)
        return [{"municipality_code": "ETH", "municipality_name": "eThekwini"}], 1

    monkeypatch.setattr(db, "list_provider_records", fake_list)
    response = client.get("/api/v1/municipalities", params={"province": "KwaZulu-Natal"})

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["items"][0]["municipality_code"] == "ETH"
    assert captured["dataset"] == "municipalities"
    assert captured["record_type"] == "municipality"
    assert captured["province_name"] == "KwaZulu-Natal"


def test_municipality_finance_endpoint_filters_real_provider_records(monkeypatch):
    captured = {}

    def fake_list(**kwargs):
        captured.update(kwargs)
        return [{"dataset": "incexp_v2", "amount": 1500000}], 1

    monkeypatch.setattr(db, "list_provider_records", fake_list)
    response = client.get(
        "/api/v1/municipalities/ETH/finance",
        params={"dataset": "incexp_v2", "financial_year": 2026},
    )

    assert response.status_code == 200
    assert response.json()["items"][0]["amount"] == 1500000
    assert captured["municipality_code"] == "ETH"
    assert captured["dataset"] == "incexp_v2"
    assert captured["financial_year"] == 2026


def test_treasury_sync_requires_admin_authorization(monkeypatch):
    monkeypatch.setenv("PROPERTYDESK_ADMIN_TOKEN", "x" * 40)
    response = client.post(
        "/api/v1/admin/sources/national-treasury-municipal-finance/sync",
        json={"include_municipalities": True},
        headers={"Authorization": "Bearer invalid"},
    )
    assert response.status_code == 401


def test_treasury_sync_persists_live_municipality_records(monkeypatch):
    from app import main
    from app.connectors.models import ConnectorResource

    monkeypatch.setenv("PROPERTYDESK_ADMIN_TOKEN", "admin-token-value-long-enough-123456")
    captured = {"records": [], "finished": []}

    class FakeRepository:
        def runnable_source_domains(self, source_id):
            assert source_id == "national-treasury-municipal-finance"
            return {"municipaldata.treasury.gov.za"}

        def start_run(self, source_id):
            return "run-live-1"

        def upsert_resource(self, source_id, resource):
            return ("resource-1", "created")

        def upsert_provider_records(self, source_id, dataset, record_type, records,
                                    run_id, source_url, source_last_updated):
            captured["records"].extend(records)
            captured["dataset"] = dataset
            captured["record_type"] = record_type
            return len(records)

        def finish_run(self, run_id, **kwargs):
            captured["finished"].append((run_id, kwargs))

    class FakeHttpClient:
        def __init__(self, allowed_hosts, **kwargs):
            assert allowed_hosts == {"municipaldata.treasury.gov.za"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

    class FakeConnector:
        def discover(self, client):
            return [ConnectorResource(
                external_id="cube:municipalities",
                title="Municipalities",
                category="municipal_finance",
                resource_type="dataset",
                source_url="https://municipaldata.treasury.gov.za/api/cubes/municipalities",
                access_classification="free_online_access",
                reuse_permission="attribution_required",
                download_permitted=True,
            )]

        def fetch_cube_model(self, client, cube):
            return {"last_updated": "2026-06"}

        def iter_facts(self, client, cube, **kwargs):
            assert cube == "municipalities"
            yield {
                "municipality.demarcation_code": "ETH",
                "municipality.name": "eThekwini",
                "municipality.province_name": "KwaZulu-Natal",
                "municipality.category": "Metropolitan",
            }

    monkeypatch.setattr(main, "SupabaseConnectorRepository", FakeRepository)
    monkeypatch.setattr(main, "SafeHttpClient", FakeHttpClient)
    monkeypatch.setattr(main, "treasury_connector", FakeConnector())

    response = client.post(
        "/api/v1/admin/sources/national-treasury-municipal-finance/sync",
        json={"include_municipalities": True},
        headers={"Authorization": "Bearer admin-token-value-long-enough-123456"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "succeeded"
    assert body["records_seen"] == 1
    assert body["records_upserted"] == 1
    assert body["source_last_updated"]["municipalities"] == "2026-06"
    assert captured["dataset"] == "municipalities"
    assert captured["record_type"] == "municipality"
    assert captured["records"][0]["municipality.demarcation_code"] == "ETH"
    assert captured["finished"][0][1]["status"] == "succeeded"
