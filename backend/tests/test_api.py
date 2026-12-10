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


def test_treasury_sync_enqueues_job_and_returns_immediately(monkeypatch):
    from app import main

    monkeypatch.setenv("PROPERTYDESK_ADMIN_TOKEN", "admin-token-value-long-enough-123456")
    captured = {}

    class FakeRepository:
        def runnable_source_domains(self, source_id):
            assert source_id == "national-treasury-municipal-finance"
            return {"municipaldata.treasury.gov.za"}

        def start_run(self, source_id):
            return "run-queued-1"

    class FakeJobStore:
        def enqueue(self, source_id, run_id, request_payload):
            captured.update(source_id=source_id, run_id=run_id, payload=request_payload)
            return {"id": "job-queued-1"}

    monkeypatch.setattr(main, "SupabaseConnectorRepository", FakeRepository)
    monkeypatch.setattr(main, "IngestionJobStore", FakeJobStore)

    response = client.post(
        "/api/v1/admin/sources/national-treasury-municipal-finance/sync",
        json={"include_municipalities": True},
        headers={"Authorization": "Bearer admin-token-value-long-enough-123456"},
    )

    assert response.status_code == 202
    assert response.json() == {
        "job_id": "job-queued-1",
        "run_id": "run-queued-1",
        "source_id": "national-treasury-municipal-finance",
        "status": "queued",
        "status_url": "/api/v1/admin/ingestion-jobs/job-queued-1",
    }
    assert captured["payload"]["include_municipalities"] is True


def test_ingestion_job_status_requires_admin_and_returns_progress(monkeypatch):
    from app import main

    monkeypatch.setenv("PROPERTYDESK_ADMIN_TOKEN", "admin-token-value-long-enough-123456")

    class FakeJobStore:
        def get(self, job_id):
            assert job_id == "job-1"
            return {
                "id": "job-1",
                "source_id": "national-treasury-municipal-finance",
                "retrieval_run_id": "run-1",
                "status": "running",
                "progress": {"dataset": "capital_v2", "next_page": 8, "records_seen": 3500},
                "last_error": None,
                "attempts": 1,
                "created_at": "2026-12-10T00:00:00Z",
                "updated_at": "2026-12-10T00:01:00Z",
                "finished_at": None,
            }

    monkeypatch.setattr(main, "IngestionJobStore", FakeJobStore)
    response = client.get(
        "/api/v1/admin/ingestion-jobs/job-1",
        headers={"Authorization": "Bearer admin-token-value-long-enough-123456"},
    )

    assert response.status_code == 200
    assert response.json()["progress"]["next_page"] == 8
    assert response.json()["status"] == "running"


def test_treasury_sync_marks_run_failed_when_job_cannot_be_queued(monkeypatch):
    from app import main

    monkeypatch.setenv("PROPERTYDESK_ADMIN_TOKEN", "admin-token-value-long-enough-123456")
    finished = []

    class FakeRepository:
        def runnable_source_domains(self, source_id):
            return {"municipaldata.treasury.gov.za"}

        def start_run(self, source_id):
            return "run-queue-failure"

        def finish_run(self, run_id, **kwargs):
            finished.append((run_id, kwargs))

    class FakeJobStore:
        def enqueue(self, source_id, run_id, request_payload):
            raise DatabaseUnavailable("database internals must not leak")

    monkeypatch.setattr(main, "SupabaseConnectorRepository", FakeRepository)
    monkeypatch.setattr(main, "IngestionJobStore", FakeJobStore)

    response = client.post(
        "/api/v1/admin/sources/national-treasury-municipal-finance/sync",
        json={"include_municipalities": True},
        headers={"Authorization": "Bearer admin-token-value-long-enough-123456"},
    )

    assert response.status_code == 503
    assert "database internals" not in response.text
    assert finished[0][0] == "run-queue-failure"
    assert finished[0][1]["status"] == "failed"


def test_resource_endpoint_exposes_direct_source_and_preview_links(monkeypatch):
    monkeypatch.setattr(
        db,
        "search_resources",
        lambda *args: ([{
            "id": "resource-1",
            "source_id": "ethekwini-edge-open-data",
            "title": "EDGE dataset — Excel",
            "description": "Public dataset",
            "category": "property",
            "resource_type": "document",
            "source_url": "https://datasets.edge.durban/resource.xlsx",
            "access_classification": "free_online_access",
            "access_notes": "Open original source",
            "reuse_permission": "unknown",
            "download_permitted": False,
            "verification_status": "preview",
            "retrieved_at": None,
            "last_verified_at": None,
            "metadata": {
                "download_url": "https://datasets.edge.durban/resource.xlsx",
                "format": "XLSX",
                "license_id": "cc-by",
                "license_title": "Creative Commons Attribution",
                "provider": "eThekwini Municipality / Durban EDGE",
                "resource_id": "resource-id-123",
                "package_name": "sample-package",
                "datastore_active": True,
            },
        }], 1),
    )

    response = client.get("/api/v1/resources?limit=1")

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["download_url"] == "https://datasets.edge.durban/resource.xlsx"
    assert item["preview_url"] == (
        "https://datasets.edge.durban/dataset/sample-package/resource/resource-id-123"
    )
    assert item["document_format"] == "XLSX"
    assert item["license_id"] == "cc-by"
    assert item["license_title"] == "Creative Commons Attribution"
    assert item["attribution"] == "eThekwini Municipality / Durban EDGE"
    assert item["download_permitted"] is False
