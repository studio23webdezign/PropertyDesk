"""ArcGIS REST catalogue discovery for municipal GIS services.

Discovery records service/layer metadata only. It deliberately does not query
feature rows or geometry; reuse permission must be assessed separately.
"""
import json
import re
from collections.abc import Sequence
from urllib.parse import urlsplit

from app.connectors.http import SafeHttpClient, SourceFetchError
from app.connectors.models import ConnectorResource
from app.schemas import SourceSummary

ETHEKWINI_GIS_HOST = "gis.durban.gov.za"
ETHEKWINI_CADASTRAL_MAPSERVER = (
    "https://gis.durban.gov.za/server/rest/services/"
    "WebViewers/EXT_Cadastral/MapServer"
)
ETHEKWINI_ENVIRONMENTAL_MAPSERVER = (
    "https://gis.durban.gov.za/server/rest/services/"
    "WebViewers/Environmental_Services_Publisher/MapServer"
)
MAX_ARCGIS_LAYERS = 250
MAX_ARCGIS_FIELDS = 250


def _category_for_layer(name: str) -> str:
    value = name.casefold()
    if any(term in value for term in ("zoning", "landuse", "land use", "student accommodation")):
        return "land_use"
    if any(term in value for term in ("parcel", "beacon", "servitude", "lease", "cadastral")):
        return "cadastre"
    if any(term in value for term in ("ward", "suburb", "boundary", "address", "road")):
        return "geography"
    if any(term in value for term in ("dmoss", "environment", "wetland", "river", "coastal")):
        return "environment"
    if any(term in value for term in ("sdf", "development", "planning", "corridor")):
        return "spatial_planning"
    return "municipal_gis"


class ArcGISMapServerConnector:
    """Discover feature-layer metadata from one allow-listed ArcGIS MapServer."""

    def __init__(
        self,
        *,
        source_id: str = "ethekwini-municipal-gis",
        service_url: str = ETHEKWINI_CADASTRAL_MAPSERVER,
        source_name: str = "eThekwini Municipality — Cadastral and Planning GIS",
    ) -> None:
        parsed = urlsplit(service_url)
        if (
            parsed.scheme != "https"
            or parsed.hostname != ETHEKWINI_GIS_HOST
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("ArcGIS service URL must use the approved eThekwini GIS host.")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,62}", source_id):
            raise ValueError("Invalid GIS source identifier.")
        self.source_id = source_id
        self.allowed_hosts = {ETHEKWINI_GIS_HOST}
        self.service_url = service_url.rstrip("/")
        self.source_name = source_name

    def describe(self) -> SourceSummary:
        return SourceSummary(
            source_id=self.source_id,
            name=self.source_name,
            category="municipal_gis",
            access_mode="official_api",
            status="preview",
        )

    def discover(self, client: SafeHttpClient) -> Sequence[ConnectorResource]:
        response = client.get(f"{self.service_url}/layers?f=pjson")
        if response.status_code != 200:
            raise SourceFetchError("ArcGIS REST returned an unexpected status.")
        try:
            payload = json.loads(response.content)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SourceFetchError("ArcGIS REST returned invalid JSON.") from exc
        if not isinstance(payload, dict):
            raise SourceFetchError("ArcGIS REST catalogue must be a JSON object.")
        if isinstance(payload.get("error"), dict):
            raise SourceFetchError("ArcGIS REST reported a service error.")

        layers = payload.get("layers")
        if not isinstance(layers, list) or len(layers) > MAX_ARCGIS_LAYERS:
            raise SourceFetchError("ArcGIS REST layer catalogue is missing or exceeds its limit.")

        resources: list[ConnectorResource] = []
        seen_ids: set[int] = set()
        for layer in layers:
            if not isinstance(layer, dict):
                continue
            layer_id = layer.get("id")
            name = layer.get("name")
            layer_type = layer.get("type")
            if layer_type != "Feature Layer":
                continue
            if not isinstance(layer_id, int) or layer_id < 0:
                raise SourceFetchError("ArcGIS feature layer has an invalid layer ID.")
            if layer_id in seen_ids:
                raise SourceFetchError("ArcGIS service contains duplicate feature layer IDs.")
            if not isinstance(name, str) or not name.strip():
                raise SourceFetchError("ArcGIS feature layer has no valid name.")
            seen_ids.add(layer_id)

            fields = layer.get("fields", [])
            if not isinstance(fields, list) or len(fields) > MAX_ARCGIS_FIELDS:
                raise SourceFetchError("ArcGIS feature layer has an invalid field catalogue.")
            field_summary = []
            for field in fields:
                if not isinstance(field, dict):
                    continue
                field_name = field.get("name")
                field_type = field.get("type")
                if isinstance(field_name, str) and isinstance(field_type, str):
                    field_summary.append({
                        "name": field_name,
                        "type": field_type,
                        "alias": field.get("alias") if isinstance(field.get("alias"), str) else None,
                    })

            layer_url = f"{self.service_url}/{layer_id}"
            description = layer.get("description")
            copyright_text = layer.get("copyrightText")
            metadata = {
                "provider": "eThekwini Municipality",
                "protocol": "ArcGIS REST",
                "service_url": self.service_url,
                "layer_id": layer_id,
                "layer_name": name.strip(),
                "layer_type": layer_type,
                "geometry_type": layer.get("geometryType"),
                "max_record_count": layer.get("maxRecordCount"),
                "fields": field_summary,
                "extent": layer.get("extent") if isinstance(layer.get("extent"), dict) else None,
                "spatial_reference": (
                    layer.get("extent", {}).get("spatialReference")
                    if isinstance(layer.get("extent"), dict) else None
                ),
                "copyright_text": copyright_text if isinstance(copyright_text, str) else None,
                "service_item_id": (
                    layer.get("serviceItemId")
                    if isinstance(layer.get("serviceItemId"), str) else None
                ),
                "discovery_mode": "service_layer_catalogue",
                "feature_data_downloaded": False,
            }
            resources.append(
                ConnectorResource(
                    external_id=f"layer:{layer_id}",
                    title=f"eThekwini GIS — {name.strip()}",
                    category=_category_for_layer(name),
                    resource_type="map",
                    source_url=layer_url,
                    access_classification="free_online_access",
                    reuse_permission="unknown",
                    download_permitted=False,
                    description=description if isinstance(description, str) and description.strip() else None,
                    access_notes=(
                        "Public ArcGIS service endpoint. PropertyDesk stores catalogue metadata only "
                        "until redistribution rights and dataset-specific conditions are verified."
                    ),
                    metadata=metadata,
                )
            )
        return resources
