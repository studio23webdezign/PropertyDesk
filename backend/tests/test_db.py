from app import db


class FakeResponse:
    headers = {"content-range": "0-0/1"}

    def raise_for_status(self):
        return None

    def json(self):
        return [{"id": "resource-1"}]


def test_database_requires_server_environment_variables(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)

    try:
        db.list_sources()
        assert False, "Expected missing configuration to fail"
    except db.DatabaseUnavailable as exc:
        assert "not configured" in str(exc)


def test_search_uses_server_key_and_sanitised_plain_text(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "server-only-test-secret")
    captured = {}

    def fake_get(url, **kwargs):
        captured.update(url=url, **kwargs)
        return FakeResponse()

    monkeypatch.setattr(db.httpx, "get", fake_get)

    rows, count = db.search_resources("sectional titles! or *", None, 20, 0)

    assert rows == [{"id": "resource-1"}]
    assert count == 1
    assert captured["url"] == "https://example.supabase.co/rest/v1/pd_resources"
    assert captured["params"]["search_vector"] == "plfts.sectional titles or"
    assert captured["headers"]["Authorization"] == "Bearer server-only-test-secret"
    assert captured["headers"]["apikey"] == "server-only-test-secret"
    assert captured["timeout"] == 12.0
    assert captured["follow_redirects"] is False
    assert captured["trust_env"] is False


def test_create_source_uses_server_credentials_and_forces_planned_status(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "server-only-test-secret")
    captured = {}

    class CreatedResponse:
        status_code = 201

        def raise_for_status(self):
            return None

        def json(self):
            return [{
                "source_id": "municipal-boundaries",
                "name": "Municipal Boundaries",
                "category": "geography",
                "access_mode": "public_web",
                "status": "planned",
            }]

    def fake_post(url, **kwargs):
        captured.update(url=url, **kwargs)
        return CreatedResponse()

    monkeypatch.setattr(db.httpx, "post", fake_post)
    row = db.create_source({
        "source_id": "municipal-boundaries",
        "name": "Municipal Boundaries",
        "category": "geography",
        "base_url": "https://data.example.gov.za",
        "access_mode": "public_web",
        "allowed_domains": ["data.example.gov.za"],
        "status": "active",
    })

    assert row["status"] == "planned"
    assert captured["url"] == "https://example.supabase.co/rest/v1/pd_sources"
    assert captured["json"]["status"] == "planned"
    assert captured["headers"]["Authorization"] == "Bearer server-only-test-secret"
    assert captured["headers"]["apikey"] == "server-only-test-secret"
    assert captured["timeout"] == 12.0
    assert captured["trust_env"] is False


def test_create_source_maps_postgrest_duplicate_to_conflict(monkeypatch):
    from app.db import DatabaseConflict

    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "server-only-test-secret")

    class ConflictResponse:
        status_code = 409

    monkeypatch.setattr(db.httpx, "post", lambda *args, **kwargs: ConflictResponse())

    try:
        db.create_source({"source_id": "existing"})
        assert False, "Expected duplicate source to raise DatabaseConflict"
    except DatabaseConflict:
        pass
