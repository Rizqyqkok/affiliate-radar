"""Phase 4 analytics service: scoring persistence, trending radar, revenue."""
from datetime import datetime
from decimal import Decimal
import json
import math

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analyzers.revenue_estimator import estimate_revenue
from app.analyzers.scoring_engine import DEFAULT_WEIGHTS, calculate_product_score
from app.models import Product, ProductScore, ProductSnapshot, ScoringWeightConfig
from app.schemas.analytics import (
    OpportunityListResponse,
    ProductOpportunityItem,
    RecalculateResponse,
    RevenueEstimateRequest,
    RevenueEstimateResponse,
    ScoreBreakdown,
    ScoringWeightsSchema,
)
from app.utils.normalize import normalize_category


def get_or_create_weights(db: Session) -> ScoringWeightConfig:
    cfg = db.scalars(
        select(ScoringWeightConfig).where(ScoringWeightConfig.name == "default")
    ).first()
    if cfg is None:
        cfg = ScoringWeightConfig(
            name="default",
            sales_velocity_weight=DEFAULT_WEIGHTS["sales_velocity"],
            demand_weight=DEFAULT_WEIGHTS["demand"],
            commission_weight=DEFAULT_WEIGHTS["commission"],
            trend_growth_weight=DEFAULT_WEIGHTS["trend_growth"],
            competition_weight=DEFAULT_WEIGHTS["competition"],
            quality_weight=DEFAULT_WEIGHTS["quality"],
        )
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


def _weights_dict(cfg: ScoringWeightConfig) -> dict[str, Decimal]:
    return {
        "sales_velocity": cfg.sales_velocity_weight,
        "demand": cfg.demand_weight,
        "commission": cfg.commission_weight,
        "trend_growth": cfg.trend_growth_weight,
        "competition": cfg.competition_weight,
        "quality": cfg.quality_weight,
    }


def update_weights(db: Session, payload: ScoringWeightsSchema) -> ScoringWeightConfig:
    cfg = get_or_create_weights(db)
    cfg.sales_velocity_weight = payload.sales_velocity_weight
    cfg.demand_weight = payload.demand_weight
    cfg.commission_weight = payload.commission_weight
    cfg.trend_growth_weight = payload.trend_growth_weight
    cfg.competition_weight = payload.competition_weight
    cfg.quality_weight = payload.quality_weight
    db.commit()
    db.refresh(cfg)
    # Recalculate scores immediately so rankings reflect the new weights.
    recalculate_scores(db)
    return cfg


def _category_counts(db: Session) -> dict[str, int]:
    rows = db.execute(
        select(Product.category, func.count(Product.id))
        .where(Product.category.is_not(None), Product.category != "")
        .group_by(Product.category)
    ).all()
    return {cat.lower(): cnt for cat, cnt in rows if cat}


def _compute_and_store(
    db: Session,
    product: Product,
    *,
    snapshots: list[ProductSnapshot],
    cat_counts: dict[str, int],
    weights: dict[str, Decimal],
    now: datetime,
) -> ProductScore:
    cat_key = product.category.lower() if product.category else None
    peers = max(0, (cat_counts.get(cat_key, 1) - 1)) if cat_key else 0

    result = calculate_product_score(
        product,
        snapshots,
        competitor_count=peers,
        weights=weights,
    )
    row = ProductScore(
        product_id=product.id,
        sales_velocity_score=result.sales_velocity_score,
        demand_score=result.demand_score,
        commission_score=result.commission_score,
        trend_score=result.trend_score,
        competition_score=result.competition_score,
        quality_score=result.quality_score,
        total_score=result.total_score,
        data_completeness=result.data_completeness,
        trend_status=result.trend.status,
        daily_sales_velocity=result.trend.daily_sales_velocity,
        sales_growth_pct=result.trend.sales_growth_pct,
        competitor_count=result.competitor_count,
        breakdown_json=json.dumps(result.breakdown, ensure_ascii=False),
        calculated_at=now,
    )
    db.add(row)
    return row


def recalculate_scores(
    db: Session, product_id: int | None = None
) -> RecalculateResponse:
    cfg = get_or_create_weights(db)
    weights = _weights_dict(cfg)
    cat_counts = _category_counts(db)
    now = datetime.now().replace(microsecond=0)

    if product_id is not None:
        product = db.get(Product, product_id)
        if product is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product {product_id} not found",
            )
        products = [product]
    else:
        products = list(db.scalars(select(Product).order_by(Product.id)).all())

    if not products:
        return RecalculateResponse(recalculated=0, calculated_at=now)

    product_ids = [p.id for p in products]
    all_snaps = db.scalars(
        select(ProductSnapshot)
        .where(ProductSnapshot.product_id.in_(product_ids))
        .order_by(ProductSnapshot.captured_at.asc(), ProductSnapshot.id.asc())
    ).all()
    snaps_by_pid: dict[int, list[ProductSnapshot]] = {pid: [] for pid in product_ids}
    for s in all_snaps:
        snaps_by_pid[s.product_id].append(s)

    for prod in products:
        _compute_and_store(
            db,
            prod,
            snapshots=snaps_by_pid[prod.id],
            cat_counts=cat_counts,
            weights=weights,
            now=now,
        )

    db.commit()
    return RecalculateResponse(recalculated=len(products), calculated_at=now)


def _latest_scores_map(db: Session, product_ids: list[int]) -> dict[int, ProductScore]:
    if not product_ids:
        return {}
    latest_id_subq = (
        select(func.max(ProductScore.id).label("max_id"))
        .where(ProductScore.product_id.in_(product_ids))
        .group_by(ProductScore.product_id)
        .subquery()
    )
    rows = db.scalars(
        select(ProductScore).where(ProductScore.id.in_(select(latest_id_subq.c.max_id)))
    ).all()
    return {r.product_id: r for r in rows}


def _to_opportunity_item(product: Product, score: ProductScore) -> ProductOpportunityItem:
    return ProductOpportunityItem(
        product_id=product.id,
        product_name=product.product_name,
        platform_id=product.platform_id,
        platform_name=product.platform_name,
        category=product.category,
        image_url=product.image_url,
        current_price=product.current_price,
        discount_rate=product.discount_rate,
        commission_rate=product.commission_rate,
        rating=product.rating,
        total_sold=product.total_sold,
        data_source=product.data_source,
        is_demo=product.is_demo,
        total_score=score.total_score,
        data_completeness=score.data_completeness,
        trend_status=score.trend_status,
        daily_sales_velocity=score.daily_sales_velocity,
        sales_growth_pct=score.sales_growth_pct,
        competitor_count=score.competitor_count,
        sales_velocity_score=score.sales_velocity_score,
        demand_score=score.demand_score,
        commission_score=score.commission_score,
        trend_score=score.trend_score,
        competition_score=score.competition_score,
        quality_score=score.quality_score,
        breakdown=ScoreBreakdown.model_validate(json.loads(score.breakdown_json)),
        calculated_at=score.calculated_at,
    )


def get_product_score(db: Session, product_id: int) -> ProductOpportunityItem:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product {product_id} not found",
        )
    latest = _latest_scores_map(db, [product.id]).get(product.id)
    if latest is None:
        recalculate_scores(db, product_id=product.id)
        latest = _latest_scores_map(db, [product.id])[product.id]
    return _to_opportunity_item(product, latest)


def list_opportunities(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    platform_id: int | None = None,
    category: str | None = None,
    trend_status: str | None = None,
    demo_filter: str = "all",
    min_score: Decimal | None = None,
    sort_by: str = "total_score",
) -> OpportunityListResponse:
    prod_filters = []
    if platform_id is not None:
        prod_filters.append(Product.platform_id == platform_id)
    if category and category.strip():
        prod_filters.append(Product.category == normalize_category(category))
    if demo_filter == "real":
        prod_filters.append(Product.is_demo.is_(False))
    elif demo_filter == "demo":
        prod_filters.append(Product.is_demo.is_(True))

    products = list(
        db.scalars(select(Product).where(*prod_filters).order_by(Product.id)).all()
    )
    if not products:
        return OpportunityListResponse(
            items=[], total=0, page=page, page_size=page_size, total_pages=0, status_counts={}
        )

    pids = [p.id for p in products]
    scores_map = _latest_scores_map(db, pids)

    # Auto-score any product that has never been scored yet so the page is always populated cleanly.
    missing_pids = [pid for pid in pids if pid not in scores_map]
    if missing_pids:
        cfg = get_or_create_weights(db)
        weights = _weights_dict(cfg)
        cat_counts = _category_counts(db)
        now = datetime.now().replace(microsecond=0)
        snaps = db.scalars(
            select(ProductSnapshot)
            .where(ProductSnapshot.product_id.in_(missing_pids))
            .order_by(ProductSnapshot.captured_at.asc(), ProductSnapshot.id.asc())
        ).all()
        by_pid: dict[int, list[ProductSnapshot]] = {pid: [] for pid in missing_pids}
        for s in snaps:
            by_pid[s.product_id].append(s)
        prod_by_id = {p.id: p for p in products}
        for pid in missing_pids:
            scores_map[pid] = _compute_and_store(
                db,
                prod_by_id[pid],
                snapshots=by_pid[pid],
                cat_counts=cat_counts,
                weights=weights,
                now=now,
            )
        db.commit()

    paired = [_to_opportunity_item(p, scores_map[p.id]) for p in products]

    # Count trend statuses before applying trend_status filter so pills show real totals.
    status_counts: dict[str, int] = {}
    for item in paired:
        status_counts[item.trend_status] = status_counts.get(item.trend_status, 0) + 1

    if trend_status:
        paired = [i for i in paired if i.trend_status == trend_status]
    if min_score is not None:
        paired = [i for i in paired if i.total_score >= min_score]

    if sort_by == "daily_sales_velocity":
        paired.sort(
            key=lambda x: (
                x.daily_sales_velocity is not None,
                x.daily_sales_velocity or Decimal("-999999"),
                x.total_score,
            ),
            reverse=True,
        )
    elif sort_by == "commission_rate":
        paired.sort(
            key=lambda x: (
                x.commission_rate is not None,
                x.commission_rate or Decimal("-1"),
                x.total_score,
            ),
            reverse=True,
        )
    else:
        paired.sort(key=lambda x: (x.total_score, x.data_completeness, x.product_id), reverse=True)

    total = len(paired)
    start = (page - 1) * page_size
    page_items = paired[start : start + page_size]

    return OpportunityListResponse(
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
        status_counts=status_counts,
    )


def calculate_revenue(payload: RevenueEstimateRequest) -> RevenueEstimateResponse:
    result = estimate_revenue(
        clicks=payload.clicks,
        conversion_rate_pct=payload.conversion_rate_pct,
        aov=payload.aov,
        commission_rate_pct=payload.commission_rate_pct,
    )
    return RevenueEstimateResponse(**result)
