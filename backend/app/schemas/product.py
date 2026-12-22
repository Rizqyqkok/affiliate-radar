"""Pydantic v2 schemas for products.

Field names match the database columns (product_name, current_price, ...)
so there is no hidden renaming between API and DB.

Decimal values (price, commission, rating, discount) are returned as JSON
strings, e.g. "149000.00", to avoid floating-point rounding. The frontend
converts them to numbers only for display.
"""
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

# ---- reusable field types -------------------------------------------------

RequiredName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]
ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=150)
]
LongText = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=5000)
]
Url = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]

Price = Annotated[Decimal, Field(ge=0, max_digits=15, decimal_places=2)]
Discount = Annotated[Decimal, Field(ge=0, le=100, max_digits=5, decimal_places=2)]
Commission = Annotated[Decimal, Field(ge=0, le=100, max_digits=8, decimal_places=4)]
Rating = Annotated[Decimal, Field(ge=0, le=5, max_digits=4, decimal_places=2)]
Sold = Annotated[int, Field(ge=0)]

DataSource = Literal[
    "manual",
    "csv_import",
    "demo",
    "shopee_api",
    "tiktok_api",
    "apify",
    "muse_agent",
]
DemoFilter = Literal["all", "real", "demo"]

# Whitelist of sortable columns. Anything else -> 422 from FastAPI.
SortBy = Literal[
    "product_name",
    "current_price",
    "discount_rate",
    "commission_rate",
    "rating",
    "total_sold",
    "created_at",
    "updated_at",
]
SortOrder = Literal["asc", "desc"]


def _blank_to_none(value):
    """Treat "" / "   " in optional text fields as 'not provided'."""
    if isinstance(value, str) and not value.strip():
        return None
    return value


def _check_url(value: str | None) -> str | None:
    if value is None:
        return None
    if not value.lower().startswith(("http://", "https://")):
        raise ValueError("must start with http:// or https://")
    return value


def _check_image_url(value: str | None) -> str | None:
    if value is None:
        return None
    lower = value.lower()
    if lower.startswith(("http://", "https://")):
        return value
    if value.startswith(("/uploads/products/", "/static/demo/")) and ".." not in value:
        return value
    raise ValueError(
        "must start with http://, https://, or be an uploaded image path"
    )


class _ProductFields(BaseModel):
    """Optional fields shared by create and update."""

    model_config = ConfigDict(extra="forbid")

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
    data_source: DataSource | None = None
    is_demo: bool | None = None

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
        "data_source",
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


class ProductCreate(_ProductFields):
    platform_id: int = Field(gt=0)
    product_name: RequiredName


class ProductUpdate(_ProductFields):
    """PATCH body: only the fields that are sent get changed."""

    platform_id: int | None = Field(default=None, gt=0)
    product_name: RequiredName | None = None

    @model_validator(mode="after")
    def required_fields_not_null(self):
        # Sending "product_name": null would erase a required value.
        for name in ("platform_id", "product_name", "data_source", "is_demo"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    platform_id: int
    platform_name: str | None
    external_id: str | None
    product_name: str
    brand: str | None
    category: str | None
    description: str | None
    product_url: str | None
    image_url: str | None
    current_price: Decimal | None
    discount_rate: Decimal | None
    commission_rate: Decimal | None
    rating: Decimal | None
    total_sold: int | None
    data_source: str
    is_demo: bool
    created_at: datetime
    updated_at: datetime


class ProductListResponse(BaseModel):
    items: list[ProductResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class CsvImportIssue(BaseModel):
    row: int
    status: Literal["duplicate", "error"]
    product_name: str | None = None
    reason: str


class CsvImportResponse(BaseModel):
    dry_run: bool
    total_rows: int
    created: int
    skipped_duplicates: int
    failed: int
    issues: list[CsvImportIssue]


class ImageUploadResponse(BaseModel):
    image_url: str
