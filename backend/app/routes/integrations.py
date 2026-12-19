from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.integration import (
    ConnectorStatusResponse,
    SyncLogResponse,
    SyncRequest,
)
from app.services import integration_service

router = APIRouter(prefix="/api/integrations", tags=["integrations"])


@router.get("/status", response_model=list[ConnectorStatusResponse])
def get_status(db: Session = Depends(get_db)):
    return integration_service.get_connectors_status(db)


@router.post("/{platform_key}/sync", response_model=SyncLogResponse)
def sync_platform(
    platform_key: str,
    payload: SyncRequest | None = None,
    db: Session = Depends(get_db),
):
    req = payload or SyncRequest()
    return integration_service.sync_connector(
        db,
        platform_key,
        keyword=req.keyword,
        limit=req.limit,
        dry_run=req.dry_run,
    )


@router.get("/logs", response_model=list[SyncLogResponse])
def get_logs(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return integration_service.list_sync_logs(db, limit=limit)
