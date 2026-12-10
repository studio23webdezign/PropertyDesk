import os
import secrets

from fastapi import FastAPI, Header, HTTPException, Query

from app import db
from app.connectors.registry import ConnectorRegistry
from app.db import DatabaseConflict, DatabaseUnavailable
from app.schemas import (
    HealthResponse,
    ResourceListResponse,
    ResourceSummary,
    SourceListResponse,
    SourceRegistrationRequest,
    SourceSummary,
)

API_VERSION = "v1"
SERVICE_NAME = "propertydesk-api"

# Kept for connector discovery and tests; persisted source records are served from Supabase.
connector_registry = ConnectorRegistry()

app = FastAPI(
    title="PropertyDesk API",
    description="Unified API for permitted South African property information sources.",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)


def _require_admin_token(authorization: str | None) -> None:
    configured_token = os.getenv("PROPERTYDESK_ADMIN_TOKEN", "").strip()
    if len(configured_token) < 32:
        raise HTTPException(
            status_code=503,
            detail="Source administration is not securely configured.",
        )
    supplied_token = ""
    if authorization and authorization.startswith("Bearer "):
        supplied_token = authorization[7:].strip()
    if not supplied_token or not secrets.compare_digest(supplied_token, configured_token):
        raise HTTPException(status_code=401, detail="Invalid administrator credentials.")


@app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service=SERVICE_NAME,
        api_version=API_VERSION,
    )


@app.get("/api/v1/sources", response_model=SourceListResponse, tags=["sources"])
def list_sources() -> SourceListResponse:
    try:
        rows = db.list_sources()
    except DatabaseUnavailable:
        raise HTTPException(
            status_code=503,
            detail="PropertyDesk data service is temporarily unavailable.",
        )
    items = [SourceSummary.model_validate(row) for row in rows]
    return SourceListResponse(items=items, count=len(items))


@app.post("/api/v1/admin/sources", response_model=SourceSummary, status_code=201, tags=["admin"])
def register_source(
    source: SourceRegistrationRequest,
    authorization: str | None = Header(default=None),
) -> SourceSummary:
    _require_admin_token(authorization)
    try:
        row = db.create_source(source.model_dump())
    except DatabaseConflict:
        raise HTTPException(status_code=409, detail="A source with this identifier already exists.")
    except DatabaseUnavailable:
        raise HTTPException(
            status_code=503,
            detail="PropertyDesk data service is temporarily unavailable.",
        )
    return SourceSummary.model_validate(row)


@app.get("/api/v1/resources", response_model=ResourceListResponse, tags=["resources"])
def search_resources(
    q: str | None = Query(default=None, max_length=120),
    category: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ResourceListResponse:
    try:
        rows, count = db.search_resources(q, category, limit, offset)
    except DatabaseUnavailable:
        raise HTTPException(
            status_code=503,
            detail="PropertyDesk data service is temporarily unavailable.",
        )
    items = [ResourceSummary.model_validate(row) for row in rows]
    return ResourceListResponse(items=items, count=count, limit=limit, offset=offset)
