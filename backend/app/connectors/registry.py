from app.connectors.base import SourceConnector


class ConnectorRegistry:
    """In-memory registry for explicitly enabled source connectors."""

    def __init__(self) -> None:
        self._connectors: dict[str, SourceConnector] = {}

    def register(self, connector: SourceConnector) -> None:
        source = connector.describe()
        if source.source_id in self._connectors:
            raise ValueError(f"Connector already registered: {source.source_id}")
        self._connectors[source.source_id] = connector

    def get(self, source_id: str) -> SourceConnector:
        try:
            return self._connectors[source_id]
        except KeyError as exc:
            raise KeyError(f"Connector is not registered: {source_id}") from exc

    def list_sources(self):
        return [
            connector.describe()
            for connector in sorted(
                self._connectors.values(),
                key=lambda item: item.describe().name.casefold(),
            )
        ]

    def list_connectors(self) -> list[SourceConnector]:
        return [
            self._connectors[source_id]
            for source_id in sorted(self._connectors)
        ]
