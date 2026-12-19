"""phase5 connectors: api_sync_logs

Revision ID: 0006_phase5_connectors
Revises: 0005_phase4_analytics
Create Date: 2026-12-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0006_phase5_connectors"
down_revision: Union[str, Sequence[str], None] = "0005_phase4_analytics"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "api_sync_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "platform_id",
            sa.Integer(),
            sa.ForeignKey("platforms.id"),
            nullable=False,
        ),
        sa.Column("connector_name", sa.String(80), nullable=False),
        sa.Column("mode", sa.String(30), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("items_fetched", sa.Integer(), nullable=False),
        sa.Column("items_created", sa.Integer(), nullable=False),
        sa.Column("items_updated", sa.Integer(), nullable=False),
        sa.Column("snapshots_created", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
    )
    op.create_index(
        "ix_api_sync_logs_platform_started",
        "api_sync_logs",
        ["platform_id", "started_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_api_sync_logs_platform_started", table_name="api_sync_logs")
    op.drop_table("api_sync_logs")
