from datetime import datetime
from ipaddress import ip_address
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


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


class SourceRegistrationRequest(BaseModel):
    """Metadata-only onboarding. It never enables or verifies a connector."""

    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,62}$")
    name: str = Field(min_length=2, max_length=160)
    category: str = Field(min_length=2, max_length=80)
    base_url: str = Field(min_length=12, max_length=2048)
    access_mode: Literal[
        "official_api",
        "public_download",
        "public_web",
        "authenticated",
        "paid",
        "manual_reference",
    ]
    terms_url: str | None = Field(default=None, max_length=2048)
    attribution_text: str | None = Field(default=None, max_length=500)
    allowed_domains: list[str] = Field(min_length=1, max_length=20)
    minimum_request_interval_seconds: int = Field(default=3600, ge=0, le=86400)

    @field_validator("base_url", "terms_url")
    @classmethod
    def validate_https_url(cls, value: str | None) -> str | None:
        if value is None:
            return value
        parsed = urlsplit(value)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.port not in (None, 443)
        ):
            raise ValueError("URLs must use HTTPS and must not contain credentials or custom ports.")
        return value

    @field_validator("allowed_domains")
    @classmethod
    def validate_domains(cls, values: list[str]) -> list[str]:
        cleaned = []
        for value in values:
            domain = value.strip().lower().rstrip(".")
            if (
                not domain
                or "*" in domain
                or "/" in domain
                or ":" in domain
                or "@" in domain
                or domain.startswith(".")
                or domain.endswith(".")
            ):
                raise ValueError("Allowed domains must be exact hostnames; wildcards are not permitted.")
            try:
                ip_address(domain)
            except ValueError:
                pass
            else:
                raise ValueError("Allowed domains must be hostnames, not IP addresses.")
            labels = domain.split(".")
            if len(labels) < 2 or any(
                not label or len(label) > 63
                or not label[0].isalnum() or not label[-1].isalnum()
                or any(not (char.isalnum() or char == "-") for char in label)
                for label in labels
            ):
                raise ValueError("Each allowed domain must be a valid hostname.")
            if domain not in cleaned:
                cleaned.append(domain)
        return cleaned

    @model_validator(mode="after")
    def base_host_must_be_allow_listed(self):
        hostname = urlsplit(self.base_url).hostname
        if hostname is None or hostname.lower().rstrip(".") not in self.allowed_domains:
            raise ValueError("The base URL hostname must appear in allowed_domains.")
        return self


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
    download_url: str | None = None
    preview_url: str | None = None
    document_format: str | None = None
    license_id: str | None = None
    license_title: str | None = None
    attribution: str | None = None

    @model_validator(mode="before")
    @classmethod
    def expose_safe_resource_links(cls, value):
        if not isinstance(value, dict):
            return value
        row = dict(value)
        metadata = row.pop("metadata", None)
        if not isinstance(metadata, dict):
            metadata = {}
        download_url = metadata.get("download_url")
        if isinstance(download_url, str) and download_url.startswith("https://"):
            row["download_url"] = download_url
        resource_id = metadata.get("resource_id")
        package_name = metadata.get("package_name")
        if metadata.get("datastore_active") is True and isinstance(resource_id, str) and isinstance(package_name, str):
            from urllib.parse import quote
            row["preview_url"] = (
                "https://datasets.edge.durban/dataset/"
                + quote(package_name, safe="")
                + "/resource/"
                + quote(resource_id, safe="")
            )
        row["document_format"] = metadata.get("format")
        row["license_id"] = metadata.get("license_id")
        row["license_title"] = metadata.get("license_title")
        row["attribution"] = metadata.get("provider")
        return row


class ResourceListResponse(BaseModel):
    items: list[ResourceSummary]
    count: int
    limit: int
    offset: int


class TreasurySyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    include_municipalities: bool = True
    municipality_code: str | None = Field(default=None, pattern=r"^[A-Z0-9]{2,8}$")
    financial_year: int | None = Field(default=None, ge=2000, le=2100)
    datasets: list[Literal[
        "incexp_v2",
        "capital_v2",
        "financial_position_v2",
        "repmaint_v2",
        "grants_v2",
        "audit_opinions",
        "uifwexp",
    ]] = Field(default_factory=list, max_length=7)

    @model_validator(mode="after")
    def require_municipality_for_financial_data(self):
        if self.datasets and not self.municipality_code:
            raise ValueError("municipality_code is required when requesting financial datasets.")
        if not self.include_municipalities and not self.datasets:
            raise ValueError("At least one municipality or financial dataset must be requested.")
        return self


class TreasurySyncResponse(BaseModel):
    source_id: str
    run_id: str
    status: Literal["succeeded", "partial", "failed"]
    datasets_processed: list[str]
    truncated_datasets: list[str] = Field(default_factory=list)
    records_seen: int
    records_upserted: int
    municipality_code: str | None = None
    source_last_updated: dict[str, str | None] = Field(default_factory=dict)



class ConnectorRunResponse(BaseModel):
    source_id: str
    run_id: str
    status: Literal["succeeded", "failed"]
    records_seen: int
    records_created: int
    records_updated: int
    records_skipped: int
    versions_created: int


class ProviderRecordListResponse(BaseModel):
    items: list[dict]
    count: int
    limit: int
    offset: int


class TreasurySyncQueuedResponse(BaseModel):
    job_id: str
    run_id: str
    source_id: str
    status: Literal["queued"]
    status_url: str


class IngestionJobStatusResponse(BaseModel):
    id: str
    source_id: str
    retrieval_run_id: str | None = None
    status: Literal["queued", "running", "succeeded", "partial", "failed", "cancelled"]
    progress: dict = Field(default_factory=dict)
    last_error: str | None = None
    attempts: int
    created_at: datetime
    updated_at: datetime
    finished_at: datetime | None = None
