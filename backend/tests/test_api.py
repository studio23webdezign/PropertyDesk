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
