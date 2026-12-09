import pytest
from fastapi.testclient import TestClient

from app import db
from app.db import DatabaseConflict, DatabaseUnavailable
from app.main import app
from app.schemas import SourceRegistrationRequest

client = TestClient(app)


def payload():
    return {
        "source_id": "municipal-boundaries",
        "name": "Municipal Boundaries",
        "category": "geography",
        "base_url": "https://www.demarcation.org.za/data",
        "access_mode": "public_web",
        "terms_url": "https://www.demarcation.org.za/terms",
        "attribution_text": "Source: Municipal Demarcation Board",
        "allowed_domains": ["www.demarcation.org.za"],
        "minimum_request_interval_seconds": 3600,
    }


def test_source_registration_requires_admin_token(monkeypatch):
    monkeypatch.setenv("PROPERTYDESK_ADMIN_TOKEN", "test-admin-token-32-characters-minimum")
    response = client.post("/api/v1/admin/sources", json=payload())

    assert response.status_code == 401


def test_source_registration_is_disabled_without_admin_token(monkeypatch):
    monkeypatch.delenv("PROPERTYDESK_ADMIN_TOKEN", raising=False)
    response = client.post(
        "/api/v1/admin/sources",
        json=payload(),
        headers={"Authorization": "Bearer test-admin-token-32-characters-minimum"},
    )

    assert response.status_code == 503


def test_source_registration_creates_planned_catalogue_entry(monkeypatch):
    monkeypatch.setenv("PROPERTYDESK_ADMIN_TOKEN", "test-admin-token-32-characters-minimum")
    captured = {}

    def create_source(source):
        captured.update(source)
        return {
            "source_id": source["source_id"],
            "name": source["name"],
            "category": source["category"],
            "access_mode": source["access_mode"],
            "status": "planned",
            "last_checked_at": None,
            "last_verified_at": None,
        }

    monkeypatch.setattr(db, "create_source", create_source)
    response = client.post(
        "/api/v1/admin/sources",
        json=payload(),
        headers={"Authorization": "Bearer test-admin-token-32-characters-minimum"},
    )

    assert response.status_code == 201
    assert response.json()["source_id"] == "municipal-boundaries"
    assert response.json()["status"] == "planned"
    assert captured["allowed_domains"] == ["www.demarcation.org.za"]


def test_source_registration_maps_duplicate_identifier_to_conflict(monkeypatch):
    monkeypatch.setenv("PROPERTYDESK_ADMIN_TOKEN", "test-admin-token-32-characters-minimum")

    def duplicate(_source):
        raise DatabaseConflict("duplicate")

    monkeypatch.setattr(db, "create_source", duplicate)
    response = client.post(
        "/api/v1/admin/sources",
        json=payload(),
        headers={"Authorization": "Bearer test-admin-token-32-characters-minimum"},
    )

    assert response.status_code == 409


def test_source_registration_returns_safe_database_error(monkeypatch):
    monkeypatch.setenv("PROPERTYDESK_ADMIN_TOKEN", "test-admin-token-32-characters-minimum")

    def unavailable(_source):
        raise DatabaseUnavailable("private database detail")

    monkeypatch.setattr(db, "create_source", unavailable)
    response = client.post(
        "/api/v1/admin/sources",
        json=payload(),
        headers={"Authorization": "Bearer test-admin-token-32-characters-minimum"},
    )

    assert response.status_code == 503
    assert "private database detail" not in response.text


def test_source_contract_rejects_wildcard_domain():
    invalid = payload()
    invalid["allowed_domains"] = ["*.demarcation.org.za"]

    with pytest.raises(ValueError):
        SourceRegistrationRequest.model_validate(invalid)


def test_source_contract_requires_base_host_in_allow_list():
    invalid = payload()
    invalid["allowed_domains"] = ["data.demarcation.org.za"]

    with pytest.raises(ValueError, match="base URL hostname"):
        SourceRegistrationRequest.model_validate(invalid)


def test_source_contract_rejects_non_https_or_credential_urls():
    invalid = payload()
    invalid["base_url"] = "https://user:pass@www.demarcation.org.za/data"

    with pytest.raises(ValueError):
        SourceRegistrationRequest.model_validate(invalid)


def test_source_contract_rejects_ip_literal_allow_list():
    invalid = payload()
    invalid["base_url"] = "https://192.0.2.10/data"
    invalid["allowed_domains"] = ["192.0.2.10"]

    with pytest.raises(ValueError, match="IP addresses"):
        SourceRegistrationRequest.model_validate(invalid)


def test_source_registration_rejects_weak_configured_admin_token(monkeypatch):
    monkeypatch.setenv("PROPERTYDESK_ADMIN_TOKEN", "too-short")
    response = client.post(
        "/api/v1/admin/sources",
        json=payload(),
        headers={"Authorization": "Bearer too-short"},
    )

    assert response.status_code == 503
