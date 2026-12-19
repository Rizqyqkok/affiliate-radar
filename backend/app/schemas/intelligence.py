"""Pydantic v2 schemas for Phase 6 (Cross-Platform, Watchlist, Alerts, Performance, Content)."""
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.product import (
    Commission,
    DataSource,
    LongText,
    Price,
    ShortText,
    _blank_to_none,
)

MatchStatus = Literal["suggested", "confirmed", "rejected"]


class ProductBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    platform_id: int
    platform_name: str | None
    product_name: str
    brand: str | None
    category: str | None
    image_url: str | None
    current_price: Decimal | None
    commission_rate: Decimal | None
    rating: Decimal | None
    total_sold: int | None
    is_demo: bool


class ProductMatchResponse(BaseModel):
    id: int
    product_a: ProductBrief
    product_b: ProductBrief
    similarity_score: Decimal
    match_status: str
    match_reason: str | None
    comparison_note: str
    created_at: datetime
    updated_at: datetime


class MatchCreateManual(BaseModel):
    product_a_id: int = Field(gt=0)
    product_b_id: int = Field(gt=0)
    notes: ShortText | None = None


class MatchReviewRequest(BaseModel):
    match_status: Literal["confirmed", "rejected", "suggested"]


class MatchScanResponse(BaseModel):
    created: int
    updated: int
    total_pairs_checked: int


class WatchlistCreate(BaseModel):
    product_id: int = Field(gt=0)
    target_price: Price | None = None
    target_commission: Commission | None = None
    notes: LongText | None = None

    @field_validator("target_price", "target_commission", "notes", mode="before")
    @classmethod
    def blank_is_none(cls, value):
        return _blank_to_none(value)


class WatchlistUpdate(BaseModel):
    target_price: Price | None = None
    target_commission: Commission | None = None
    notes: LongText | None = None

    @field_validator("target_price", "target_commission", "notes", mode="before")
    @classmethod
    def blank_is_none(cls, value):
        return _blank_to_none(value)


class WatchlistResponse(BaseModel):
    id: int
    product_id: int
    target_price: Decimal | None
    target_commission: Decimal | None
    notes: str | None
    created_at: datetime
    product: ProductBrief
    target_price_met: bool
    target_commission_met: bool


class AlertResponse(BaseModel):
    id: int
    product_id: int
    product_name: str
    platform_name: str | None
    alert_type: str
    severity: str
    title: str
    message: str
    is_read: bool
    created_at: datetime


class AlertCheckResponse(BaseModel):
    created: int
    unread_total: int


class PerformanceCreate(BaseModel):
    platform_id: int = Field(gt=0)
    product_id: int | None = Field(default=None, gt=0)
    external_product_name: ShortText | None = None
    clicks: int = Field(default=0, ge=0)
    orders: int = Field(default=0, ge=0)
    gmv: Price | None = None
    commission: Price | None = None
    report_date: date
    source: DataSource = "manual"

    @field_validator("product_id", "external_product_name", "gmv", "commission", mode="before")
    @classmethod
    def blank_is_none(cls, value):
        return _blank_to_none(value)


class PerformanceItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    platform_id: int
    platform_name: str | None
    product_id: int | None
    product_name: str | None
    external_product_name: str | None
    clicks: int
    orders: int
    gmv: Decimal | None
    commission: Decimal | None
    report_date: date
    source: str
    created_at: datetime


class PerformanceDailyPoint(BaseModel):
    report_date: date
    clicks: int
    orders: int
    gmv: Decimal
    commission: Decimal


class PerformanceSummaryResponse(BaseModel):
    total_records: int
    total_clicks: int
    total_orders: int
    total_gmv: Decimal
    total_commission: Decimal
    actual_cvr_pct: Decimal | None
    actual_epc: Decimal | None
    daily: list[PerformanceDailyPoint]
    items: list[PerformanceItemResponse]


class ContentAngleItem(BaseModel):
    angle: str
    suggestion: str
    basis: str


class ContentAnglesResponse(BaseModel):
    product_id: int
    product_name: str
    angles: list[ContentAngleItem]
