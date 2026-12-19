from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ScoringWeightConfig(Base):
    """Configurable weights (percent, must sum to 100) for Product Scoring."""

    __tablename__ = "scoring_weights"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    sales_velocity_weight: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False
    )
    demand_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    commission_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    trend_growth_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    competition_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    quality_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class ProductScore(Base):
    """Explainable 0-100 opportunity score calculated from real product + snapshot data."""

    __tablename__ = "product_scores"
    __table_args__ = (
        Index("ix_product_scores_product_calc", "product_id", "calculated_at"),
        Index("ix_product_scores_total", "total_score"),
        Index("ix_product_scores_trend_status", "trend_status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
    )
    sales_velocity_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    demand_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    commission_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    trend_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    competition_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    quality_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    total_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    data_completeness: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    trend_status: Mapped[str] = mapped_column(String(30), nullable=False)
    daily_sales_velocity: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    sales_growth_pct: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    competitor_count: Mapped[int] = mapped_column(Integer, nullable=False)
    breakdown_json: Mapped[str] = mapped_column(Text, nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )
