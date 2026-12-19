"""phase3 snapshots & product provenance/discount

1. Adds `discount_rate`, `data_source`, and `is_demo` to `products`.
2. Tags existing `[DEMO]%` products as `is_demo = 1, data_source = 'demo'`.
3. Creates `product_snapshots` for timestamped price/sales/commission/rating history.
4. Backfills an initial snapshot for existing products that already have metrics.

Revision ID: 0004_phase3_snapshots
Revises: 0003_product_url_hash
Create Date: 2026-12-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004_phase3_snapshots"
down_revision: Union[str, Sequence[str], None] = "0003_product_url_hash"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "products", sa.Column("discount_rate", sa.Numeric(5, 2), nullable=True)
    )
    op.add_column(
        "products",
        sa.Column(
            "data_source",
            sa.String(50),
            nullable=False,
            server_default=sa.text("'manual'"),
        ),
    )
    op.add_column(
        "products",
        sa.Column(
            "is_demo",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.create_index("ix_products_is_demo", "products", ["is_demo"], unique=False)

    # Clearly mark any existing [DEMO] rows as demo data.
    op.execute(
        "UPDATE products SET is_demo = 1, data_source = 'demo' "
        "WHERE product_name LIKE '[DEMO]%'"
    )

    op.create_table(
        "product_snapshots",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "product_id",
            sa.BigInteger(),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("price", sa.Numeric(15, 2), nullable=True),
        sa.Column("original_price", sa.Numeric(15, 2), nullable=True),
        sa.Column("discount_rate", sa.Numeric(5, 2), nullable=True),
        sa.Column("total_sold", sa.BigInteger(), nullable=True),
        sa.Column("commission_rate", sa.Numeric(8, 4), nullable=True),
        sa.Column("rating", sa.Numeric(4, 2), nullable=True),
        sa.Column("review_count", sa.BigInteger(), nullable=True),
        sa.Column(
            "source",
            sa.String(50),
            nullable=False,
            server_default=sa.text("'manual'"),
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "captured_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_snapshots_product_captured",
        "product_snapshots",
        ["product_id", "captured_at"],
        unique=False,
    )

    # Seed one initial observation for existing products that already have metrics.
    op.execute(
        """
        INSERT INTO product_snapshots
            (product_id, price, discount_rate, total_sold, commission_rate, rating, source, notes, captured_at)
        SELECT
            id, current_price, discount_rate, total_sold, commission_rate, rating,
            data_source, 'Initial snapshot backfilled on Phase 3 migration', created_at
        FROM products
        WHERE current_price IS NOT NULL
           OR total_sold IS NOT NULL
           OR commission_rate IS NOT NULL
           OR rating IS NOT NULL
        """
    )


def downgrade() -> None:
    op.drop_index("ix_snapshots_product_captured", table_name="product_snapshots")
    op.drop_table("product_snapshots")
    op.drop_index("ix_products_is_demo", table_name="products")
    op.drop_column("products", "is_demo")
    op.drop_column("products", "data_source")
    op.drop_column("products", "discount_rate")
