from urllib.parse import urlsplit

from app.connectors.ethekwini_fews_links import EThekwiniFewsLinksConnector


def test_fews_catalogue_is_link_only_and_does_not_fetch_telemetry():
    connector = EThekwiniFewsLinksConnector()
    resources = connector.discover(None)

    assert len(resources) == 6
    assert all(resource.download_permitted is False for resource in resources)
    assert all(resource.metadata["data_fetched"] is False for resource in resources)
    assert all(resource.metadata["link_only"] is True for resource in resources)
    assert all(resource.metadata["api_requires_registration"] is True for resource in resources)
    assert all(resource.metadata["commercial_reuse_requires_permission"] is True for resource in resources)
    assert all(resource.metadata["life_safety_use"] is False for resource in resources)


def test_fews_links_use_only_the_exact_municipal_host():
    connector = EThekwiniFewsLinksConnector()
    hosts = {urlsplit(resource.source_url).hostname for resource in connector.discover(None)}
    assert hosts == connector.allowed_hosts
