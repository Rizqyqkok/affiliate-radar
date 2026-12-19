"""Pydantic v2 schemas for Phase 4 analytics (scoring, trends, revenue)."""
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

TrendStatus = Literal[
    "emerging",
    "trending",
    "stable",
    "saturated",
    "declining",
    "insufficient_data",
]


class ScoringWeightsSchema(BaseModel):
    sales_velocity_weight: Decimal = Field(ge=0, le=100)
    demand_weight: Decimal = Field(ge=0, le=100)
    commission_weight: Decimal = Field(ge=0, le=100)
    trend_growth_weight: Decimal = Field(ge=0, le=100)
    competition_weight: Decimal = Field(ge=0, le=100)
    quality_weight: Decimal = Field(ge=0, le=100)

    @model_validator(mode="after")
    def total_must_be_100(self):
        total = (
            self.sales_velocity_weight
            + self.demand_weight
            + self.commission_weight
            + self.trend_growth_weight
            + self.competition_weight
            + self.quality_weight
        )
        if abs(total - Decimal("100")) > Decimal("0.01"):
            raise ValueError(f"All scoring weights must sum to 100% (got {total}%).")
        return self


class ScoringWeightsResponse(ScoringWeightsSchema):
    model_config = ConfigDict(from_attributes=True)
    name: str
    updated_at: datetime


class ScoreFactorItem(BaseModel):
    key: str
    label: str
    score: float | None
    configured_weight: float
    effective_weight: float
    contribution: float | None
    available: bool
    note: str


class ScoreBreakdown(BaseModel):
    factors: list[ScoreFactorItem]
    missing_indicators: list[str]
    data_completeness_pct: float
    trend_explanation: str
    snapshot_count: int
    is_demo: bool


class ProductOpportunityItem(BaseModel):
    product_id: int
    product_name: str
    platform_id: int
    platform_name: str | None
    category: str | None
    image_url: str | None
    current_price: Decimal | None
    discount_rate: Decimal | None
    commission_rate: Decimal | None
    rating: Decimal | None
    total_sold: int | None
    data_source: str
    is_demo: bool
    total_score: Decimal
    data_completeness: Decimal
    trend_status: str
    daily_sales_velocity: Decimal | None
    sales_growth_pct: Decimal | None
    competitor_count: int
    sales_velocity_score: Decimal | None
    demand_score: Decimal | None
    commission_score: Decimal | None
    trend_score: Decimal | None
    competition_score: Decimal | None
    quality_score: Decimal | None
    breakdown: ScoreBreakdown
    calculated_at: datetime


class OpportunityListResponse(BaseModel):
    items: list[ProductOpportunityItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    status_counts: dict[str, int]


class RecalculateResponse(BaseModel):
    recalculated: int
    calculated_at: datetime


class RevenueEstimateRequest(BaseModel):
    clicks: int = Field(ge=0, le=100_000_000)
    conversion_rate_pct: Decimal = Field(ge=0, le=100)
    aov: Decimal = Field(ge=0)
    commission_rate_pct: Decimal = Field(ge=0, le=100)


class RevenueScenario(BaseModel):
    label: str
    conversion_rate_pct: Decimal
    estimated_orders: Decimal
    estimated_gmv: Decimal
    estimated_commission: Decimal


class RevenueEstimateResponse(BaseModel):
    clicks: int
    conversion_rate_pct: Decimal
    aov: Decimal
    commission_rate_pct: Decimal
    estimated_orders: Decimal
    estimated_gmv: Decimal
    estimated_commission: Decimal
    earnings_per_click: Decimal
    scenarios: list[RevenueScenario]
    is_projection: bool
    disclaimer: str
