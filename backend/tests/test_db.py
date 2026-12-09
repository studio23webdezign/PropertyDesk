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

    def fake_get(url, params, headers, timeout):
        captured.update(url=url, params=params, headers=headers, timeout=timeout)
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
