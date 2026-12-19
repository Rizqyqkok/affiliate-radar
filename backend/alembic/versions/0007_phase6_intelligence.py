"""phase6 intelligence: product_matches, watchlists, alerts, affiliate_performance

Revision ID: 0007_phase6_intelligence
Revises: 0006_phase5_connectors
Create Date: 2026-12-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0007_phase6_intelligence"
down_revision: Union[str, Sequence[str], None] = "0006_phase5_connectors"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "product_matches",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "product_a_id",
            sa.BigInteger(),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "product_b_id",
            sa.BigInteger(),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("similarity_score", sa.Numeric(5, 2), nullable=False),
        sa.Column(
            "match_status",
            sa.String(20),
            nullable=False,
            server_default=sa.text("'suggested'"),
        ),
        sa.Column("match_reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "product_a_id", "product_b_id", name="uq_product_match_pair"
        ),
    )
    op.create_index(
        "ix_product_matches_status", "product_matches", ["match_status"], unique=False
    )

    op.create_table(
        "watchlists",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "product_id",
            sa.BigInteger(),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("target_price", sa.Numeric(15, 2), nullable=True),
        sa.Column("target_commission", sa.Numeric(8, 4), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    op.create_table(
        "alerts",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "product_id",
            sa.BigInteger(),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("alert_type", sa.String(40), nullable=False),
        sa.Column(
            "severity",
            sa.String(20),
            nullable=False,
            server_default=sa.text("'info'"),
        ),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "is_read",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_alerts_read_created", "alerts", ["is_read", "created_at"], unique=False
    )

    op.create_table(
        "affiliate_performance",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "platform_id",
            sa.Integer(),
            sa.ForeignKey("platforms.id"),
            nullable=False,
        ),
        sa.Column(
            "product_id",
            sa.BigInteger(),
            sa.ForeignKey("products.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("external_product_name", sa.String(300), nullable=True),
        sa.Column("clicks", sa.BigInteger(), nullable=False),
        sa.Column("orders", sa.BigInteger(), nullable=False),
        sa.Column("gmv", sa.Numeric(15, 2), nullable=True),
        sa.Column("commission", sa.Numeric(15, 2), nullable=True),
        sa.Column("report_date", sa.Date(), nullable=False),
        sa.Column(
            "source",
            sa.String(50),
            nullable=False,
            server_default=sa.text("'manual'"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_aff_perf_date_platform",
        "affiliate_performance",
        ["report_date", "platform_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_aff_perf_date_platform", table_name="affiliate_performance")
    op.drop_table("affiliate_performance")
    op.drop_index("ix_alerts_read_created", table_name="alerts")
    op.drop_table("alerts")
    op.drop_table("watchlists")
    op.drop_index("ix_product_matches_status", table_name="product_matches")
    op.drop_table("product_matches")
