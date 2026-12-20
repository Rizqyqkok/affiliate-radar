from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.integration import (
    ConnectorStatusResponse,
    ConversionSyncRequest,
    ShortLinkRequest,
    ShortLinkResponse,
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
        sort_type=req.sort_type,
        is_ams_offer=req.is_ams_offer,
        is_key_seller=req.is_key_seller,
    )


@router.post("/shopee/short-link", response_model=ShortLinkResponse)
def create_shopee_short_link(payload: ShortLinkRequest):
    short_link = integration_service.generate_shopee_short_link(
        payload.origin_url, sub_ids=payload.sub_ids
    )
    return ShortLinkResponse(origin_url=payload.origin_url, short_link=short_link)


@router.post("/shopee/sync-conversions", response_model=SyncLogResponse)
def sync_shopee_conversions(
    payload: ConversionSyncRequest | None = None,
    db: Session = Depends(get_db),
):
    req = payload or ConversionSyncRequest()
    return integration_service.sync_shopee_conversions(
        db,
        days=req.days,
        limit=req.limit,
        dry_run=req.dry_run,
    )


@router.get("/logs", response_model=list[SyncLogResponse])
def get_logs(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return integration_service.list_sync_logs(db, limit=limit)
