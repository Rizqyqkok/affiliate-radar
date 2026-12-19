from datetime import datetime

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.product import CsvImportResponse
from app.schemas.snapshot import (
    SnapshotCreate,
    SnapshotListResponse,
    SnapshotResponse,
)
from app.services import snapshot_service

router = APIRouter(prefix="/api/products", tags=["snapshots"])


@router.get("/snapshots/import-template")
def download_snapshot_template():
    content = snapshot_service.build_snapshot_template_csv()
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="affiliate-radar-snapshots-template.csv"'
        },
    )


@router.post("/snapshots/import-csv", response_model=CsvImportResponse)
async def import_snapshots_csv(
    file: UploadFile = File(...),
    dry_run: bool = Query(False),
    db: Session = Depends(get_db),
):
    raw = await file.read(snapshot_service.MAX_SNAPSHOT_CSV_BYTES + 1)
    return snapshot_service.import_snapshots_csv(db, raw, dry_run=dry_run)


@router.get("/{product_id}/snapshots", response_model=SnapshotListResponse)
def list_snapshots(
    product_id: int,
    limit: int = Query(200, ge=1, le=1000),
    from_date: datetime | None = Query(None),
    to_date: datetime | None = Query(None),
    db: Session = Depends(get_db),
):
    return snapshot_service.list_snapshots(
        db, product_id, limit=limit, from_date=from_date, to_date=to_date
    )


@router.post(
    "/{product_id}/snapshots",
    response_model=SnapshotResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_snapshot(
    product_id: int,
    data: SnapshotCreate,
    db: Session = Depends(get_db),
):
    return snapshot_service.create_snapshot(db, product_id, data)


@router.delete(
    "/{product_id}/snapshots/{snapshot_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_snapshot(
    product_id: int,
    snapshot_id: int,
    db: Session = Depends(get_db),
):
    snapshot_service.delete_snapshot(db, product_id, snapshot_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
