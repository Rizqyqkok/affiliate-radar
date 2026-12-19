"""baseline: Phase 1 schema (platforms, products)

Represents the tables that Phase 1 created with Base.metadata.create_all().
Existing databases are marked with `alembic stamp 0001_baseline` instead of
running this, so no data is touched. Fresh databases run it normally.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001_baseline"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "platforms",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(50), nullable=False, unique=True),
    )
    op.create_table(
        "products",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "platform_id",
            sa.Integer(),
            sa.ForeignKey("platforms.id"),
            nullable=False,
        ),
        sa.Column("external_id", sa.String(150), nullable=False),
        sa.Column("product_name", sa.Text(), nullable=False),
        sa.Column("brand", sa.String(150), nullable=True),
        sa.Column("category", sa.String(150), nullable=True),
        sa.Column("product_url", sa.Text(), nullable=True),
        sa.Column("image_url", sa.Text(), nullable=True),
        sa.Column("current_price", sa.Numeric(15, 2), nullable=True),
        sa.Column("commission_rate", sa.Numeric(8, 4), nullable=True),
        sa.Column("rating", sa.Numeric(4, 2), nullable=True),
        sa.Column("total_sold", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "platform_id", "external_id", name="uq_product_platform_external"
        ),
    )


def downgrade() -> None:
    op.drop_table("products")
    op.drop_table("platforms")
