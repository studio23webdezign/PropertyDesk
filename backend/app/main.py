from fastapi import FastAPI, HTTPException, Query

from app import db
from app.connectors.registry import ConnectorRegistry
from app.db import DatabaseUnavailable
from app.schemas import (
    HealthResponse,
    ResourceListResponse,
    ResourceSummary,
    SourceListResponse,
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


@app.exception_handler(DatabaseUnavailable)
def database_unavailable_handler(_request, _exc: DatabaseUnavailable):
    raise HTTPException(
        status_code=503,
        detail="PropertyDesk data service is temporarily unavailable.",
    )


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
