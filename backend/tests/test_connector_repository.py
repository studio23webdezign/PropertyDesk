import httpx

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


def test_source_is_runnable_requires_approved_catalogue_status(monkeypatch):
    def handler(method, url, **kwargs):
        assert method == "GET"
        assert url.endswith("/pd_sources")
        assert kwargs["params"]["select"] == "status"
        return response(method, url, [{"status": "preview"}])

    configure_repository(monkeypatch, handler)
    assert SupabaseConnectorRepository().source_is_runnable("example") is True


def test_planned_source_is_not_runnable(monkeypatch):
    def handler(method, url, **kwargs):
        return response(method, url, [{"status": "planned"}])

    configure_repository(monkeypatch, handler)
    assert SupabaseConnectorRepository().source_is_runnable("example") is False


def test_missing_source_is_not_runnable(monkeypatch):
    def handler(method, url, **kwargs):
        return response(method, url, [])

    configure_repository(monkeypatch, handler)
    assert SupabaseConnectorRepository().source_is_runnable("missing") is False


def test_unchanged_resource_is_not_counted_as_updated_and_keeps_verification(monkeypatch):
    resource = make_resource()
    existing = {
        "id": "resource-1",
        "title": resource.title,
        "description": resource.description,
        "category": resource.category,
        "resource_type": resource.resource_type,
        "source_url": resource.source_url,
        "access_classification": resource.access_classification,
        "access_notes": resource.access_notes,
        "reuse_permission": resource.reuse_permission,
        "download_permitted": resource.download_permitted,
        "metadata": resource.metadata,
    }
    patches = []

    def handler(method, url, **kwargs):
        if method == "GET":
            return response(method, url, [existing])
        patches.append(kwargs.get("json"))
        return response(method, url, status=204)

    configure_repository(monkeypatch, handler)
    resource_id, state = SupabaseConnectorRepository().upsert_resource("example", resource)

    assert resource_id == "resource-1"
    assert state == "unchanged"
    assert len(patches) == 1
    assert set(patches[0]) == {"retrieved_at"}
    assert "verification_status" not in patches[0]


def test_document_resources_create_document_metadata_record(monkeypatch):
    resource = make_resource(resource_type="document")
    existing = {
        "id": "resource-1",
        "title": "Old title",
        "description": None,
        "category": resource.category,
        "resource_type": resource.resource_type,
        "source_url": resource.source_url,
        "access_classification": resource.access_classification,
        "access_notes": None,
        "reuse_permission": resource.reuse_permission,
        "download_permitted": resource.download_permitted,
        "metadata": resource.metadata,
    }
    document_inserts = []

    def handler(method, url, **kwargs):
        if method == "GET" and url.endswith("/pd_resources"):
            return response(method, url, [existing])
        if method == "GET" and url.endswith("/pd_documents"):
            assert kwargs["params"]["resource_id"] == "eq.resource-1"
            assert kwargs["params"]["document_url"] == f"eq.{resource.source_url}"
            return response(method, url, [])
        if method == "PATCH":
            return response(method, url, status=204)
        if method == "POST" and url.endswith("/pd_documents"):
            document_inserts.append(kwargs["json"])
            return response(method, url, status=201)
        raise AssertionError(f"Unexpected request: {method} {url}")

    configure_repository(monkeypatch, handler)
    resource_id, state = SupabaseConnectorRepository().upsert_resource("example", resource)

    assert resource_id == "resource-1"
    assert state == "updated"
    assert len(document_inserts) == 1
    assert document_inserts[0]["resource_id"] == "resource-1"
    assert document_inserts[0]["document_url"] == resource.source_url
    assert document_inserts[0]["download_permitted"] is False


def test_document_metadata_updates_matching_url_without_touching_sibling_documents(monkeypatch):
    resource = make_resource(resource_type="document")
    existing_resource = {
        "id": "resource-1",
        "title": resource.title,
        "description": resource.description,
        "category": resource.category,
        "resource_type": resource.resource_type,
        "source_url": resource.source_url,
        "access_classification": resource.access_classification,
        "access_notes": resource.access_notes,
        "reuse_permission": resource.reuse_permission,
        "download_permitted": resource.download_permitted,
        "metadata": resource.metadata,
    }
    patches = []

    def handler(method, url, **kwargs):
        if method == "GET" and url.endswith("/pd_resources"):
            return response(method, url, [existing_resource])
        if method == "GET" and url.endswith("/pd_documents"):
            assert kwargs["params"]["document_url"] == f"eq.{resource.source_url}"
            return response(method, url, [{"id": "document-matching-url"}])
        if method == "PATCH":
            patches.append((url, kwargs["params"], kwargs["json"]))
            return response(method, url, status=204)
        raise AssertionError(f"Unexpected request: {method} {url}")

    configure_repository(monkeypatch, handler)
    resource_id, state = SupabaseConnectorRepository().upsert_resource("example", resource)

    assert resource_id == "resource-1"
    assert state == "unchanged"
    assert len(patches) == 2
    document_patch = next(patch for patch in patches if patch[0].endswith("/pd_documents"))
    assert document_patch[1]["id"] == "eq.document-matching-url"
    assert document_patch[2]["document_url"] == resource.source_url



def test_new_resource_uses_database_preview_default_without_overwriting_on_conflict(monkeypatch):
    resource = make_resource()
    inserted = []

    def handler(method, url, **kwargs):
        if method == "GET" and url.endswith("/pd_resources"):
            return response(method, url, [])
        if method == "POST" and url.endswith("/pd_resources"):
            inserted.append(kwargs["json"])
            return response(method, url, [{"id": "resource-created"}], status=201)
        raise AssertionError(f"Unexpected request: {method} {url}")

    configure_repository(monkeypatch, handler)
    resource_id, state = SupabaseConnectorRepository().upsert_resource("example", resource)

    assert resource_id == "resource-created"
    assert state == "created"
    assert len(inserted) == 1
    assert "verification_status" not in inserted[0]



def test_source_allowed_domains_are_read_from_catalogue_and_normalized(monkeypatch):
    def handler(method, url, **kwargs):
        assert method == "GET"
        assert kwargs["params"]["select"] == "allowed_domains"
        return response(method, url, [{"allowed_domains": ["DATA.EXAMPLE.GOV.ZA.", "other.example.org"]}])

    configure_repository(monkeypatch, handler)
    assert SupabaseConnectorRepository().source_allowed_domains("example") == {
        "data.example.gov.za", "other.example.org"
    }
