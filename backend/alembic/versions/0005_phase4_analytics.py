"""phase4 analytics: scoring_weights & product_scores

Revision ID: 0005_phase4_analytics
Revises: 0004_phase3_snapshots
Create Date: 2026-12-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_phase4_analytics"
down_revision: Union[str, Sequence[str], None] = "0004_phase3_snapshots"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "scoring_weights",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(50), nullable=False, unique=True),
        sa.Column("sales_velocity_weight", sa.Numeric(5, 2), nullable=False),
        sa.Column("demand_weight", sa.Numeric(5, 2), nullable=False),
        sa.Column("commission_weight", sa.Numeric(5, 2), nullable=False),
        sa.Column("trend_growth_weight", sa.Numeric(5, 2), nullable=False),
        sa.Column("competition_weight", sa.Numeric(5, 2), nullable=False),
        sa.Column("quality_weight", sa.Numeric(5, 2), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    # Default blueprint weights (sum = 100%).
    op.execute(
        """
        INSERT INTO scoring_weights
            (name, sales_velocity_weight, demand_weight, commission_weight,
             trend_growth_weight, competition_weight, quality_weight)
        VALUES ('default', 25.00, 20.00, 20.00, 15.00, 10.00, 10.00)
        """
    )

    op.create_table(
        "product_scores",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "product_id",
            sa.BigInteger(),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("sales_velocity_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("demand_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("commission_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("trend_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("competition_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("quality_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("total_score", sa.Numeric(5, 2), nullable=False),
        sa.Column("data_completeness", sa.Numeric(5, 2), nullable=False),
        sa.Column("trend_status", sa.String(30), nullable=False),
        sa.Column("daily_sales_velocity", sa.Numeric(12, 2), nullable=True),
        sa.Column("sales_growth_pct", sa.Numeric(8, 2), nullable=True),
        sa.Column("competitor_count", sa.Integer(), nullable=False),
        sa.Column("breakdown_json", sa.Text(), nullable=False),
        sa.Column(
            "calculated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_product_scores_product_calc",
        "product_scores",
        ["product_id", "calculated_at"],
        unique=False,
    )
    op.create_index(
        "ix_product_scores_total",
        "product_scores",
        ["total_score"],
        unique=False,
    )
    op.create_index(
        "ix_product_scores_trend_status",
        "product_scores",
        ["trend_status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_product_scores_trend_status", table_name="product_scores")
    op.drop_index("ix_product_scores_total", table_name="product_scores")
    op.drop_index("ix_product_scores_product_calc", table_name="product_scores")
    op.drop_table("product_scores")
    op.drop_table("scoring_weights")
