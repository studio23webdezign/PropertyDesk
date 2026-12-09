from datetime import datetime, timezone

import pytest

from app.connectors.registry import ConnectorRegistry
from app.schemas import SourceSummary


class ExampleConnector:
    def describe(self) -> SourceSummary:
        return SourceSummary(
            source_id="example",
            name="Example source",
            category="government",
            access_mode="public_web",
            status="preview",
            last_checked_at=datetime.now(timezone.utc),
        )


def test_registry_lists_registered_connectors():
    registry = ConnectorRegistry()
    registry.register(ExampleConnector())

    sources = registry.list_sources()

    assert len(sources) == 1
    assert sources[0].source_id == "example"


def test_registry_rejects_duplicate_source_ids():
    registry = ConnectorRegistry()
    registry.register(ExampleConnector())

    with pytest.raises(ValueError, match="already registered"):
        registry.register(ExampleConnector())
