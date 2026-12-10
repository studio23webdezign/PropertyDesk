from collections.abc import Sequence
from typing import Protocol

from app.connectors.http import SafeHttpClient
from app.connectors.models import ConnectorResource
from app.schemas import SourceSummary


class SourceConnector(Protocol):
    """Contract implemented by each independent data-source connector."""

    def describe(self) -> SourceSummary:
        """Return source metadata; this must not perform a network request."""
        ...

    def discover(self, client: SafeHttpClient) -> Sequence[ConnectorResource]:
        """Discover resources using only the supplied allow-listed HTTP client."""
        ...
