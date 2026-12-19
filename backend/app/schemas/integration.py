"""Pydantic v2 schemas for Phase 5 authorized marketplace integrations."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ConnectorStatusResponse(BaseModel):
    platform_key: str
    platform_name: str
    connector_name: str
    configured: bool
    missing_env_vars: list[str]
    official_docs_url: str
    required_scopes: list[str]
    notes: str
    last_sync_at: datetime | None = None
    last_sync_status: str | None = None


class SyncRequest(BaseModel):
    keyword: str | None = Field(default=None, max_length=150)
    limit: int = Field(default=20, ge=1, le=50)
    dry_run: bool = False


class SyncLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    platform_id: int
    platform_name: str | None
    connector_name: str
    mode: str
    status: str
    items_fetched: int
    items_created: int
    items_updated: int
    snapshots_created: int
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None
