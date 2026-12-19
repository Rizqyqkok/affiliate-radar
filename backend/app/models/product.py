from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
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


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        # external_id is optional (manual products don't have one).
        # MySQL allows many NULLs in a UNIQUE index, so this only blocks
        # duplicate marketplace IDs on the same platform.
        UniqueConstraint(
            "platform_id",
            "external_id",
            name="uq_product_platform_external",
        ),
        Index("ix_products_category", "category"),
        Index("ix_products_created_at", "created_at"),
        Index("ix_products_is_demo", "is_demo"),
        UniqueConstraint("product_url_hash", name="uq_product_url_hash"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    platform_id: Mapped[int] = mapped_column(
        ForeignKey("platforms.id"),
        nullable=False,
    )
    external_id: Mapped[str | None] = mapped_column(String(150))
    product_name: Mapped[str] = mapped_column(Text, nullable=False)
    brand: Mapped[str | None] = mapped_column(String(150))
    category: Mapped[str | None] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(Text)
    product_url: Mapped[str | None] = mapped_column(Text)
    # sha256 of the normalised product_url (see app/utils/normalize.py).
    # UNIQUE -> the database itself refuses duplicate product links.
    product_url_hash: Mapped[str | None] = mapped_column(String(64))
    image_url: Mapped[str | None] = mapped_column(Text)
    current_price: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    discount_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    commission_rate: Mapped[Decimal | None] = mapped_column(Numeric(8, 4))
    rating: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    # NULL = unknown. 0 would wrongly claim "sold zero units".
    total_sold: Mapped[int | None] = mapped_column(BigInteger)
    # Provenance: manual | csv_import | demo | shopee_api | tiktok_api
    data_source: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        server_default=text("'manual'"),
    )
    is_demo: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("0"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    platform: Mapped[Platform] = relationship(lazy="joined")

    @property
    def platform_name(self) -> str | None:
        return self.platform.name if self.platform else None
