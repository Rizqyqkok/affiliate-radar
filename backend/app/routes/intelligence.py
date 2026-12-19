from decimal import Decimal

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.intelligence import (
    AlertCheckResponse,
    AlertResponse,
    ContentAnglesResponse,
    MatchCreateManual,
    MatchReviewRequest,
    MatchScanResponse,
    MatchStatus,
    PerformanceCreate,
    PerformanceItemResponse,
    PerformanceSummaryResponse,
    ProductMatchResponse,
    WatchlistCreate,
    WatchlistResponse,
    WatchlistUpdate,
)
from app.schemas.product import CsvImportResponse
from app.services import intelligence_service

router = APIRouter(prefix="/api", tags=["intelligence"])


# ---- Cross-Platform Matching --------------------------------------------

@router.get("/cross-platform/matches", response_model=list[ProductMatchResponse])
def list_matches(
    match_status: MatchStatus | None = Query(None),
    db: Session = Depends(get_db),
):
    return intelligence_service.list_matches(db, match_status=match_status)


@router.post("/cross-platform/scan", response_model=MatchScanResponse)
def scan_matches(
    min_similarity: Decimal = Query(Decimal("45.00"), ge=10, le=100),
    db: Session = Depends(get_db),
):
    return intelligence_service.scan_cross_platform_matches(
        db, min_similarity=min_similarity
    )


@router.post(
    "/cross-platform/matches",
    response_model=ProductMatchResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_manual_match(
    payload: MatchCreateManual, db: Session = Depends(get_db)
):
    return intelligence_service.create_manual_match(db, payload)


@router.patch("/cross-platform/matches/{match_id}", response_model=ProductMatchResponse)
def review_match(
    match_id: int, payload: MatchReviewRequest, db: Session = Depends(get_db)
):
    return intelligence_service.review_match(db, match_id, payload.match_status)


@router.delete(
    "/cross-platform/matches/{match_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_match(match_id: int, db: Session = Depends(get_db)):
    intelligence_service.delete_match(db, match_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---- Watchlist ----------------------------------------------------------

@router.get("/watchlist", response_model=list[WatchlistResponse])
def list_watchlist(db: Session = Depends(get_db)):
    return intelligence_service.list_watchlist(db)


@router.post(
    "/watchlist",
    response_model=WatchlistResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_watchlist(payload: WatchlistCreate, db: Session = Depends(get_db)):
    return intelligence_service.add_to_watchlist(db, payload)


@router.patch("/watchlist/{watchlist_id}", response_model=WatchlistResponse)
def update_watchlist(
    watchlist_id: int, payload: WatchlistUpdate, db: Session = Depends(get_db)
):
    return intelligence_service.update_watchlist_item(db, watchlist_id, payload)


@router.delete("/watchlist/{watchlist_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_watchlist(watchlist_id: int, db: Session = Depends(get_db)):
    intelligence_service.remove_from_watchlist(db, watchlist_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---- Alerts -------------------------------------------------------------

@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(
    unread_only: bool = Query(False),
    db: Session = Depends(get_db),
):
    return intelligence_service.list_alerts(db, unread_only=unread_only)


@router.post("/alerts/check", response_model=AlertCheckResponse)
def check_alerts(db: Session = Depends(get_db)):
    return intelligence_service.check_and_generate_alerts(db)


@router.post("/alerts/read-all")
def read_all_alerts(db: Session = Depends(get_db)):
    count = intelligence_service.mark_all_alerts_read(db)
    return {"marked_read": count}


@router.patch("/alerts/{alert_id}/read", response_model=AlertResponse)
def read_alert(
    alert_id: int,
    is_read: bool = Query(True),
    db: Session = Depends(get_db),
):
    return intelligence_service.mark_alert_read(db, alert_id, is_read=is_read)


@router.delete("/alerts/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_alert(alert_id: int, db: Session = Depends(get_db)):
    intelligence_service.delete_alert(db, alert_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---- Affiliate Performance ----------------------------------------------

@router.get("/performance", response_model=PerformanceSummaryResponse)
def list_performance(
    platform_id: int | None = Query(None, gt=0),
    db: Session = Depends(get_db),
):
    return intelligence_service.list_performance(db, platform_id=platform_id)


@router.get("/performance/import-template")
def download_performance_template():
    return Response(
        content=intelligence_service.build_performance_template_csv(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="affiliate-radar-performance-template.csv"'
        },
    )


@router.post("/performance/import-csv", response_model=CsvImportResponse)
async def import_performance_csv(
    file: UploadFile = File(...),
    dry_run: bool = Query(False),
    db: Session = Depends(get_db),
):
    raw = await file.read(2 * 1024 * 1024 + 1)
    return intelligence_service.import_performance_csv(db, raw, dry_run=dry_run)


@router.post(
    "/performance",
    response_model=PerformanceItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_performance(payload: PerformanceCreate, db: Session = Depends(get_db)):
    return intelligence_service.create_performance(db, payload)


@router.delete("/performance/{perf_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_performance(perf_id: int, db: Session = Depends(get_db)):
    intelligence_service.delete_performance(db, perf_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---- Content Angles -----------------------------------------------------

@router.get(
    "/products/{product_id}/content-angles",
    response_model=ContentAnglesResponse,
)
def content_angles(product_id: int, db: Session = Depends(get_db)):
    return intelligence_service.get_product_content_angles(db, product_id)
