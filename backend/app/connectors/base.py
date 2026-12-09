from typing import Protocol

from app.schemas import SourceSummary


class SourceConnector(Protocol):
    """Contract implemented by each independent data-source connector."""

    def describe(self) -> SourceSummary:
        """Return source metadata; this must not perform a network request."""
        ...
