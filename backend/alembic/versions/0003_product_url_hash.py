"""product url hash: prevent duplicate product links

Adds products.product_url_hash (sha256 of the normalised URL) with a UNIQUE
index. Existing rows are backfilled; if two existing rows already share a
link, only the oldest keeps the hash (the others stay NULL and are reported
in the migration output) so the upgrade never fails or deletes data.

Revision ID: 0003_product_url_hash
Revises: 0002_phase2_products
Create Date: 2026-12-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.utils.normalize import product_url_hash


revision: str = "0003_product_url_hash"
down_revision: Union[str, Sequence[str], None] = "0002_phase2_products"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "products", sa.Column("product_url_hash", sa.String(64), nullable=True)
    )

    # Backfill existing rows (oldest first).
    conn = op.get_bind()
    rows = conn.execute(
        sa.text(
            "SELECT id, product_url FROM products "
            "WHERE product_url IS NOT NULL ORDER BY id"
        )
    ).all()
    seen: dict[str, int] = {}
    for row_id, url in rows:
        digest = product_url_hash(url)
        if digest is None:
            continue
        if digest in seen:
            print(
                f"  [0003] product {row_id} has the same link as product "
                f"{seen[digest]}; left without hash, please review."
            )
            continue
        seen[digest] = row_id
        conn.execute(
            sa.text("UPDATE products SET product_url_hash = :h WHERE id = :i"),
            {"h": digest, "i": row_id},
        )

    op.create_unique_constraint(
        "uq_product_url_hash", "products", ["product_url_hash"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_product_url_hash", "products", type_="unique")
    op.drop_column("products", "product_url_hash")
