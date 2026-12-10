from dataclasses import dataclass, field
import re
from typing import Any


@dataclass(frozen=True, slots=True)
class ConnectorResource:
    """A provider-discovered resource before it is persisted in the catalogue."""

    external_id: str
    title: str
    category: str
    resource_type: str
    source_url: str
    access_classification: str
    reuse_permission: str = "unknown"
    download_permitted: bool = False
    description: str | None = None
    access_notes: str | None = None
    content_hash: str | None = None
    source_etag: str | None = None
    source_last_modified: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        required = {
            "external_id": self.external_id,
            "title": self.title,
            "category": self.category,
            "source_url": self.source_url,
        }
        missing = [name for name, value in required.items() if not value.strip()]
        if missing:
            raise ValueError(f"Connector resource requires: {', '.join(missing)}")

        if self.content_hash is not None and not re.fullmatch(r"[0-9a-fA-F]{64}", self.content_hash):
            raise ValueError("content_hash must be a 64-character SHA-256 hex digest.")

        if self.access_classification not in {
            "free_download",
            "free_online_access",
            "paid_service",
            "registration_required",
            "request_from_authority",
        }:
            raise ValueError("Unsupported access classification.")

        if self.reuse_permission not in {
            "unknown", "permitted", "attribution_required", "restricted", "prohibited"
        }:
            raise ValueError("Unsupported reuse permission.")
