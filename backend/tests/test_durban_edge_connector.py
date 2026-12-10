import json
import httpx
import pytest

from app.connectors.durban_edge import DurbanEdgeCKANConnector, EDGE_CKAN_BASE
from app.connectors.http import SafeHttpClient, SourceFetchError


def _client(payload, status=200):
    def handler(request):
        assert request.url.host == "datasets.edge.durban"
        assert request.url.path == "/api/3/action/package_search"
        return httpx.Response(status, json=payload, request=request)
    return SafeHttpClient(
        {"datasets.edge.durban"},
        transport=httpx.MockTransport(handler),
    )


def test_discovers_dataset_resources_without_downloading_file_bodies():
    payload = {"success": True, "result": {"count": 1, "results": [{
        "id": "package-1",
        "name": "building-plans",
        "title": "eThekwini Building Plans",
        "notes": "Building plan counts.",
        "license_id": "cc-by",
        "license_title": "Creative Commons Attribution",
        "resources": [{
            "id": "resource-1",
            "name": "Building plans workbook",
            "url": "https://datasets.edge.durban/dataset/building-plans/resource/abc/download/building-plans.xlsx",
            "format": "XLSX",
            "size": 1024,
        }],
    }]}}
    with _client(payload) as client:
        resources = DurbanEdgeCKANConnector().discover(client)
    assert len(resources) == 1
    resource = resources[0]
    assert resource.external_id == "resource:resource-1"
    assert resource.category == "property"
    assert resource.resource_type == "document"
    assert resource.download_permitted is False
    assert resource.metadata["file_downloaded"] is False
    assert resource.metadata["license_id"] == "cc-by"


def test_rejects_failed_ckan_response():
    with _client({"success": False, "error": {"message": "unavailable"}}) as client:
        with pytest.raises(SourceFetchError):
            DurbanEdgeCKANConnector().discover(client)


def test_rejects_catalogue_larger_than_page_limit():
    with _client({"success": True, "result": {"count": 101, "results": []}}) as client:
        with pytest.raises(SourceFetchError):
            DurbanEdgeCKANConnector().discover(client)


def test_connector_has_exact_host_allowlist():
    assert DurbanEdgeCKANConnector().allowed_hosts == {"datasets.edge.durban"}
