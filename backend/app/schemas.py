from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    api_version: str


class SourceSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str
    name: str
    category: str
    access_mode: Literal[
        "official_api",
        "public_download",
        "public_web",
        "authenticated",
        "paid",
        "manual_reference",
    ]
    status: Literal["planned", "preview", "active", "degraded", "disabled"]
    last_checked_at: datetime | None = None
    last_verified_at: datetime | None = None


class SourceListResponse(BaseModel):
    items: list[SourceSummary]
    count: int


class ResourceSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    source_id: str
    title: str
    description: str | None = None
    category: str
    resource_type: Literal[
        "document", "dataset", "service", "information", "map", "contact", "legislation"
    ]
    source_url: str
    access_classification: Literal[
        "free_download",
        "free_online_access",
        "paid_service",
        "registration_required",
        "request_from_authority",
    ]
    access_notes: str | None = None
    reuse_permission: Literal[
        "unknown", "permitted", "attribution_required", "restricted", "prohibited"
    ]
    download_permitted: bool
    verification_status: Literal[
        "preview", "verified", "needs_review", "unavailable", "superseded"
    ]
    retrieved_at: datetime | None = None
    last_verified_at: datetime | None = None


class ResourceListResponse(BaseModel):
    items: list[ResourceSummary]
    count: int
    limit: int
    offset: int
