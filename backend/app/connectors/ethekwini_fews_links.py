"""Link-only catalogue for the eThekwini municipal telemetry portal.

The portal's terms require registration for API access and prohibit commercial
exploitation without written permission. This connector only records official
public-facing links; it does not call the API, cache readings, or mirror images.
"""
from collections.abc import Sequence

from app.connectors.models import ConnectorResource
from app.schemas import SourceSummary

FEWS_HOST = "data.ethekwinifews.durban"
FEWS_BASE = "https://data.ethekwinifews.durban"

FEEDS = [
    ("portal", "eThekwini Data Feeds — Environmental Telemetry Portal", "https://data.ethekwinifews.durban/", "Official portal for rainfall, river levels, tides, waves, weather stations and coastal cameras."),
    ("rainfall", "eThekwini Data Feeds — Rainfall", "https://data.ethekwinifews.durban/instrument/rain", "Rainfall observations, including five-minute, hourly and daily totals where available."),
    ("cameras", "eThekwini Data Feeds — Coastal and River-Mouth Cameras", "https://data.ethekwinifews.durban/instrument/cameras", "Municipal coastal and river-mouth camera views. Images may be delayed or unavailable; not for surveillance."),
    ("weather-stations", "eThekwini Data Feeds — Weather Stations", "https://data.ethekwinifews.durban/instrument/stations", "Weather observations including solar radiation, pressure, humidity, wind speed and temperature."),
    ("tides", "eThekwini Data Feeds — Tide Levels", "https://data.ethekwinifews.durban/instrument/tide", "Tidal water-level information referenced to the Chart Datum Point."),
    ("river-and-storm", "eThekwini Data Feeds — River and Storm Monitoring", "https://data.ethekwinifews.durban/instrument/storm", "Municipal storm and water-level monitoring entry point; use the portal to confirm the current feed label and availability."),
]


class EThekwiniFewsLinksConnector:
    source_id = "ethekwini-fews-telemetry"
    allowed_hosts = {FEWS_HOST}

    def describe(self) -> SourceSummary:
        return SourceSummary(
            source_id=self.source_id,
            name="eThekwini Municipality — Environmental Telemetry Data Feeds",
            category="environmental_telemetry",
            access_mode="public_web",
            status="preview",
        )

    def discover(self, client) -> Sequence[ConnectorResource]:
        return [
            ConnectorResource(
                external_id=f"feed:{feed_id}",
                title=title,
                category="environment",
                resource_type="information",
                source_url=url,
                access_classification="free_online_access",
                reuse_permission="unknown",
                download_permitted=False,
                description=description,
                access_notes=(
                    "Link to the original municipal portal. API access may require registration and an API key. "
                    "The portal terms prohibit commercial exploitation or resale without written permission. "
                    "Reference data only; not an official life-safety warning system. PropertyDesk does not "
                    "retrieve, cache, or redistribute telemetry or camera content."
                ),
                metadata={
                    "provider": "eThekwini Municipality",
                    "feed_id": feed_id,
                    "portal": FEWS_BASE,
                    "terms_url": FEWS_BASE,
                    "api_requires_registration": True,
                    "commercial_reuse_requires_permission": True,
                    "life_safety_use": False,
                    "link_only": True,
                    "data_fetched": False,
                    "geographic_coverage": "eThekwini Metropolitan Municipality",
                    "attribution": "Source: eThekwini Municipality Data Feeds Portal",
                },
            )
            for feed_id, title, url, description in FEEDS
        ]
