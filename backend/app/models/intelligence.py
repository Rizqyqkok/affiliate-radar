from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.platform import Platform
from app.models.product import Product


class ProductMatch(Base):
    """Cross-platform product match pair (Shopee <-> TikTok Shop) with manual review."""

    __tablename__ = "product_matches"
    __table_args__ = (
        UniqueConstraint("product_a_id", "product_b_id", name="uq_product_match_pair"),
        Index("ix_product_matches_status", "match_status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    product_a_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False
    )
    product_b_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False
    )
    similarity_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    match_status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'suggested'")
    )  # suggested | confirmed | rejected
    match_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    product_a: Mapped[Product] = relationship(
        foreign_keys=[product_a_id], lazy="joined"
    )
    product_b: Mapped[Product] = relationship(
        foreign_keys=[product_b_id], lazy="joined"
    )


class WatchlistItem(Base):
    """Products pinned by the user for price/commission monitoring."""

    __tablename__ = "watchlists"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    target_price: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    target_commission: Mapped[Decimal | None] = mapped_column(Numeric(8, 4))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    product: Mapped[Product] = relationship(lazy="joined")


class Alert(Base):
    """Actionable notifications triggered from real snapshot/score/target events."""

    __tablename__ = "alerts"
    __table_args__ = (Index("ix_alerts_read_created", "is_read", "created_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False
    )
    alert_type: Mapped[str] = mapped_column(String(40), nullable=False)
    severity: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'info'")
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("0")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    product: Mapped[Product] = relationship(lazy="joined")


class AffiliatePerformance(Base):
    """Actual affiliate performance records imported from official reports or entered manually."""

    __tablename__ = "affiliate_performance"
    __table_args__ = (Index("ix_aff_perf_date_platform", "report_date", "platform_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    platform_id: Mapped[int] = mapped_column(
        ForeignKey("platforms.id"), nullable=False
    )
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL")
    )
    external_product_name: Mapped[str | None] = mapped_column(String(300))
    clicks: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    orders: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    gmv: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    commission: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    report_date: Mapped[date] = mapped_column(Date, nullable=False)
    source: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default=text("'manual'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    platform: Mapped[Platform] = relationship(lazy="joined")
    product: Mapped[Product | None] = relationship(lazy="joined")

    @property
    def platform_name(self) -> str | None:
        return self.platform.name if self.platform else None
