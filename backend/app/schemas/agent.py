"""Pydantic schemas for external agent / Muse.ai endpoints."""
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.schemas.analytics import ProductOpportunityItem
from app.schemas.intelligence import ContentAngleItem
from app.schemas.product import (
    Commission,
    Discount,
    LongText,
    Price,
    ProductResponse,
    Rating,
    RequiredName,
    ShortText,
    Sold,
    Url,
    _blank_to_none,
    _check_image_url,
    _check_url,
)


class AgentIngestItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform_id: int | None = Field(default=None, gt=0)
    platform_name: Literal["Shopee", "TikTok Shop"] | None = None
    product_name: RequiredName
    external_id: ShortText | None = None
    brand: ShortText | None = None
    category: ShortText | None = None
    description: LongText | None = None
    product_url: Url | None = None
    image_url: Url | None = None
    current_price: Price | None = None
    discount_rate: Discount | None = None
    commission_rate: Commission | None = None
    rating: Rating | None = None
    total_sold: Sold | None = None
    data_source: Literal["apify", "muse_agent", "manual"] = "apify"

    @field_validator(
        "external_id",
        "brand",
        "category",
        "description",
        "product_url",
        "image_url",
        "current_price",
        "discount_rate",
        "commission_rate",
        "rating",
        "total_sold",
        mode="before",
    )
    @classmethod
    def blank_is_none(cls, value):
        return _blank_to_none(value)

    @field_validator("product_url")
    @classmethod
    def valid_product_url(cls, value):
        return _check_url(value)

    @field_validator("image_url")
    @classmethod
    def valid_image_url(cls, value):
        return _check_image_url(value)

    @model_validator(mode="after")
    def require_platform(self):
        if self.platform_id is None and self.platform_name is None:
            raise ValueError("Provide either platform_id or platform_name")
        return self


class AgentIngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[AgentIngestItem] = Field(min_length=1, max_length=50)
    recalculate: bool = True


class AgentIngestIssue(BaseModel):
    index: int
    product_name: str
    status: Literal["error"] = "error"
    reason: str


class AgentIngestResponse(BaseModel):
    created: int
    updated: int
    skipped: int
    failed: int
    product_ids: list[int]
    issues: list[AgentIngestIssue]


class AgentBriefingResponse(BaseModel):
    total_real_products: int
    unread_alerts: int
    watchlist_count: int
    preset_categories: list[str]
    top_opportunities: list[ProductOpportunityItem]
    trending_products: list[ProductOpportunityItem]


class AgentCreativeBriefResponse(BaseModel):
    product: ProductResponse
    score: ProductOpportunityItem
    content_angles: list[ContentAngleItem]
    missing_fields: list[str]
    compliance_reminders: list[str]
