import json

import httpx
import pytest

from app.connectors.http import SafeHttpClient, SourceFetchError
from app.connectors.ethekwini_gis import (
    ArcGISMapServerConnector,
    ETHEKWINI_ENVIRONMENTAL_MAPSERVER,
)


BASE = "https://gis.durban.gov.za/server/rest/services/Test/MapServer"


def _client(payload, status_code=200):
    def handler(request):
        assert str(request.url) == f"{BASE}/layers?f=pjson"
        return httpx.Response(status_code, json=payload, request=request)

    return SafeHttpClient(
        {"gis.durban.gov.za"},
        transport=httpx.MockTransport(handler),
    )


def test_discovers_feature_layers_without_downloading_features():
    payload = {
        "layers": [
            {"id": 5, "name": "Cadastral", "type": "Group Layer", "subLayerIds": [17]},
            {
                "id": 17,
                "name": "Parcels",
                "type": "Feature Layer",
                "geometryType": "esriGeometryPolygon",
                "maxRecordCount": 1000,
                "fields": [
                    {"name": "OBJECTID", "type": "esriFieldTypeOID", "alias": "Object ID"},
                    {"name": "SUBURB", "type": "esriFieldTypeString", "alias": "Suburb"},
                ],
                "copyrightText": "Municipality",
            },
        ]
    }
    connector = ArcGISMapServerConnector(service_url=BASE)
    with _client(payload) as client:
        resources = connector.discover(client)

    assert len(resources) == 1
    resource = resources[0]
    assert resource.external_id == "layer:17"
    assert resource.category == "cadastre"
    assert resource.resource_type == "map"
    assert resource.download_permitted is False
    assert resource.reuse_permission == "unknown"
    assert resource.metadata["geometry_type"] == "esriGeometryPolygon"
    assert [field["name"] for field in resource.metadata["fields"]] == ["OBJECTID", "SUBURB"]
    assert resource.metadata["feature_data_downloaded"] is False


def test_empty_service_returns_no_resources():
    with _client({"layers": []}) as client:
        assert ArcGISMapServerConnector(service_url=BASE).discover(client) == []


@pytest.mark.parametrize("payload", [
    {"error": {"code": 500, "message": "Service unavailable"}},
    {"layers": "not-a-list"},
    [],
])
def test_rejects_invalid_arcgis_catalogue(payload):
    with _client(payload) as client:
        with pytest.raises(SourceFetchError):
            ArcGISMapServerConnector(service_url=BASE).discover(client)


def test_rejects_duplicate_feature_layer_ids():
    payload = {
        "layers": [
            {"id": 17, "name": "Parcels", "type": "Feature Layer"},
            {"id": 17, "name": "Parcels copy", "type": "Feature Layer"},
        ]
    }
    with _client(payload) as client:
        with pytest.raises(SourceFetchError, match="duplicate"):
            ArcGISMapServerConnector(service_url=BASE).discover(client)


def test_rejects_unapproved_service_host():
    with pytest.raises(ValueError):
        ArcGISMapServerConnector(
            service_url="https://example.com/server/rest/services/Test/MapServer"
        )


def test_environmental_service_has_distinct_source_identity():
    connector = ArcGISMapServerConnector(
        source_id="ethekwini-environmental-gis",
        service_url=ETHEKWINI_ENVIRONMENTAL_MAPSERVER,
        source_name="eThekwini Municipality — Environmental Services GIS",
    )
    summary = connector.describe()
    assert summary.source_id == "ethekwini-environmental-gis"
    assert summary.name.endswith("Environmental Services GIS")
    assert connector.service_url == ETHEKWINI_ENVIRONMENTAL_MAPSERVER


def test_electricity_supply_service_has_distinct_source_identity():
    connector = ArcGISMapServerConnector(
        source_id="ethekwini-electricity-gis",
        service_url="https://gis.durban.gov.za/server/rest/services/NERSA_Map_MIL1/MapServer",
        source_name="eThekwini Municipality — Electricity Supply and Energy GIS",
    )
    summary = connector.describe()
    assert summary.source_id == "ethekwini-electricity-gis"
    assert connector.allowed_hosts == {"gis.durban.gov.za"}
    assert connector.service_url.endswith("/NERSA_Map_MIL1/MapServer")


@pytest.mark.parametrize(
    "source_id,service_url,source_name",
    [
        (
            "ethekwini-infrastructure-gis",
            "https://gis.durban.gov.za/server/rest/services/WebViewers/Infrastructural_Services_Publisher/MapServer",
            "eThekwini Municipality — Water, Sanitation, Stormwater and Infrastructure GIS",
        ),
        (
            "ethekwini-social-services-gis",
            "https://gis.durban.gov.za/server/rest/services/WebViewers/Social_Services_Publisher/MapServer",
            "eThekwini Municipality — Social Facilities and Transport GIS",
        ),
        (
            "ethekwini-open-spaces-gis",
            "https://gis.durban.gov.za/server/rest/services/WebViewers/Open_Spaces/MapServer",
            "eThekwini Municipality — Open Spaces and Municipal Land GIS",
        ),
        (
            "ethekwini-roads-gis",
            "https://gis.durban.gov.za/server/rest/services/MapServices/Roads/MapServer",
            "eThekwini Municipality — Roads GIS",
        ),
        (
            "ethekwini-current-cadastral-gis",
            "https://gis.durban.gov.za/server/rest/services/WebViewers/External_Cadastral_Services_Publisher/MapServer",
            "eThekwini Municipality — Current Cadastral and Planning GIS",
        ),
    ],
)
def test_expanded_official_gis_services_use_distinct_source_ids(
    source_id, service_url, source_name
):
    connector = ArcGISMapServerConnector(
        source_id=source_id,
        service_url=service_url,
        source_name=source_name,
    )
    assert connector.describe().source_id == source_id
    assert connector.allowed_hosts == {"gis.durban.gov.za"}
    assert connector.service_url == service_url
