from fastapi.testclient import TestClient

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


def test_sources_endpoint_is_empty_until_connectors_are_enabled():
    response = client.get("/api/v1/sources")

    assert response.status_code == 200
    assert response.json() == {"items": [], "count": 0}
