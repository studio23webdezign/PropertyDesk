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
