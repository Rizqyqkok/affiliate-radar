from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ProductSnapshot(Base):
    """Timestamped historical observation of a product's metrics.

    Every row records what was observed at `captured_at` and where the value
    came from (`source`). Missing metrics stay NULL rather than 0.
    """

    __tablename__ = "product_snapshots"
    __table_args__ = (
        Index("ix_snapshots_product_captured", "product_id", "captured_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
    )
    price: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    original_price: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    discount_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    total_sold: Mapped[int | None] = mapped_column(BigInteger)
    commission_rate: Mapped[Decimal | None] = mapped_column(Numeric(8, 4))
    rating: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    review_count: Mapped[int | None] = mapped_column(BigInteger)
    source: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        server_default=text("'manual'"),
    )
    notes: Mapped[str | None] = mapped_column(Text)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )
