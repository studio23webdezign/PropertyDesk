from urllib.parse import urlsplit

from app.connectors.ethekwini_planning_documents import (
    DOCUMENTS,
    EThekwiniPlanningDocumentsConnector,
)


def test_planning_catalogue_is_metadata_only_and_covers_key_official_documents():
    connector = EThekwiniPlanningDocumentsConnector()
    resources = connector.discover(None)

    assert len(resources) == len(DOCUMENTS)
    assert len({resource.external_id for resource in resources}) == len(resources)
    assert all(resource.download_permitted is False for resource in resources)
    assert all(resource.metadata["file_downloaded"] is False for resource in resources)
    assert all(urlsplit(resource.source_url).scheme == "https" for resource in resources)

    titles = {resource.title for resource in resources}
    assert "eThekwini Integrated Development Plan 2026/2027" in titles
    assert "eThekwini Municipal Spatial Development Framework 2026/2027" in titles
    assert "eThekwini Planning and Land Use Management By-law, 2016" in titles
    assert "eThekwini Service Delivery and Budget Implementation Plan 2026/2027" in titles


def test_all_document_hosts_match_exact_connector_allowlist():
    connector = EThekwiniPlanningDocumentsConnector()
    hosts = {urlsplit(resource.source_url).hostname for resource in connector.discover(None)}
    assert hosts <= connector.allowed_hosts
