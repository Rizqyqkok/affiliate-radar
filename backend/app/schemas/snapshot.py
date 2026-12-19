"""Pydantic v2 schemas for historical product snapshots."""
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.product import (
    Commission,
    DataSource,
    Discount,
    LongText,
    Price,
    Rating,
    Sold,
    _blank_to_none,
)


class SnapshotCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    price: Price | None = None
    original_price: Price | None = None
    discount_rate: Discount | None = None
    total_sold: Sold | None = None
    commission_rate: Commission | None = None
    rating: Rating | None = None
    review_count: Sold | None = None
    source: DataSource = "manual"
    notes: LongText | None = None
    captured_at: datetime | None = None
    sync_product: bool = True

    @field_validator(
        "price",
        "original_price",
        "discount_rate",
        "total_sold",
        "commission_rate",
        "rating",
        "review_count",
        "notes",
        "captured_at",
        mode="before",
    )
    @classmethod
    def blank_is_none(cls, value):
        return _blank_to_none(value)

    @field_validator("captured_at")
    @classmethod
    def normalize_captured_at(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        # Convert timezone-aware timestamps to naive local time (consistent with MySQL NOW()).
        if value.tzinfo is not None:
            return value.astimezone().replace(tzinfo=None)
        return value

    @model_validator(mode="after")
    def require_at_least_one_metric(self):
        metrics = (
            self.price,
            self.original_price,
            self.discount_rate,
            self.total_sold,
            self.commission_rate,
            self.rating,
            self.review_count,
        )
        if all(v is None for v in metrics):
            raise ValueError(
                "Provide at least one metric (price, discount_rate, total_sold, "
                "commission_rate, rating, or review_count)."
            )
        return self


class SnapshotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    price: Decimal | None
    original_price: Decimal | None
    discount_rate: Decimal | None
    total_sold: int | None
    commission_rate: Decimal | None
    rating: Decimal | None
    review_count: int | None
    source: str
    notes: str | None
    captured_at: datetime


class SnapshotSummary(BaseModel):
    total: int
    first_captured_at: datetime | None
    latest_captured_at: datetime | None
    price_change: Decimal | None
    sold_change: int | None
    commission_change: Decimal | None
    rating_change: Decimal | None


class SnapshotListResponse(BaseModel):
    product_id: int
    product_name: str
    summary: SnapshotSummary
    items: list[SnapshotResponse]


class DashboardSummaryResponse(BaseModel):
    total_products: int
    real_products: int
    demo_products: int
    total_snapshots: int
    products_with_history: int
    trending_products: int
    hot_opportunities: int
    marketplaces: int
