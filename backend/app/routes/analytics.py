from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.analytics import (
    OpportunityListResponse,
    ProductOpportunityItem,
    RecalculateResponse,
    RevenueEstimateRequest,
    RevenueEstimateResponse,
    ScoringWeightsResponse,
    ScoringWeightsSchema,
    TrendStatus,
)
from app.schemas.product import DemoFilter
from app.services import analytics_service

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/weights", response_model=ScoringWeightsResponse)
def get_weights(db: Session = Depends(get_db)):
    return analytics_service.get_or_create_weights(db)


@router.put("/weights", response_model=ScoringWeightsResponse)
def update_weights(
    payload: ScoringWeightsSchema, db: Session = Depends(get_db)
):
    return analytics_service.update_weights(db, payload)


@router.post("/recalculate", response_model=RecalculateResponse)
def recalculate(
    product_id: int | None = Query(None, gt=0),
    db: Session = Depends(get_db),
):
    return analytics_service.recalculate_scores(db, product_id=product_id)


@router.get("/opportunities", response_model=OpportunityListResponse)
def list_opportunities(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    platform_id: int | None = Query(None, gt=0),
    category: str | None = Query(None, max_length=150),
    trend_status: TrendStatus | None = Query(None),
    demo_filter: DemoFilter = "all",
    min_score: Decimal | None = Query(None, ge=0, le=100),
    sort_by: Literal["total_score", "daily_sales_velocity", "commission_rate"] = "total_score",
    db: Session = Depends(get_db),
):
    return analytics_service.list_opportunities(
        db,
        page=page,
        page_size=page_size,
        platform_id=platform_id,
        category=category,
        trend_status=trend_status,
        demo_filter=demo_filter,
        min_score=min_score,
        sort_by=sort_by,
    )


@router.get("/trending", response_model=OpportunityListResponse)
def list_trending(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    platform_id: int | None = Query(None, gt=0),
    category: str | None = Query(None, max_length=150),
    trend_status: TrendStatus | None = Query(None),
    demo_filter: DemoFilter = "all",
    db: Session = Depends(get_db),
):
    return analytics_service.list_opportunities(
        db,
        page=page,
        page_size=page_size,
        platform_id=platform_id,
        category=category,
        trend_status=trend_status,
        demo_filter=demo_filter,
        sort_by="daily_sales_velocity",
    )


@router.get("/products/{product_id}/score", response_model=ProductOpportunityItem)
def get_product_score(product_id: int, db: Session = Depends(get_db)):
    return analytics_service.get_product_score(db, product_id)


@router.post("/revenue-estimate", response_model=RevenueEstimateResponse)
def estimate_revenue(payload: RevenueEstimateRequest):
    return analytics_service.calculate_revenue(payload)
