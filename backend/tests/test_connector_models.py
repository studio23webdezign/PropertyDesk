import pytest

from app.connectors.models import ConnectorResource


def test_connector_resource_accepts_known_access_and_reuse_values():
    resource = ConnectorResource(
        external_id="municipal-boundaries-2026",
        title="Municipal boundaries",
        category="geography",
        resource_type="map",
        source_url="https://data.example.gov.za/boundaries",
        access_classification="free_online_access",
    )

    assert resource.reuse_permission == "unknown"
    assert resource.download_permitted is False


def test_connector_resource_rejects_blank_identity():
    with pytest.raises(ValueError, match="external_id"):
        ConnectorResource(
            external_id="",
            title="Boundaries",
            category="geography",
            resource_type="map",
            source_url="https://data.example.gov.za/boundaries",
            access_classification="free_online_access",
        )


def test_connector_resource_rejects_unsupported_access_classification():
    with pytest.raises(ValueError, match="access classification"):
        ConnectorResource(
            external_id="boundaries",
            title="Boundaries",
            category="geography",
            resource_type="map",
            source_url="https://data.example.gov.za/boundaries",
            access_classification="free",
        )


def test_connector_resource_rejects_invalid_content_hash():
    with pytest.raises(ValueError, match="SHA-256"):
        ConnectorResource(
            external_id="boundaries",
            title="Boundaries",
            category="geography",
            resource_type="map",
            source_url="https://data.example.gov.za/boundaries",
            access_classification="free_online_access",
            content_hash="not-a-sha256",
        )
