"""Expand wishlist description without removing the old column.

Revision ID: 6e829b7c1a40
Revises: 097b917cc3f3
"""

from alembic import op
import sqlalchemy as sa


revision = "6e829b7c1a40"
down_revision = "097b917cc3f3"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("wishlists", sa.Column("details", sa.Text(), nullable=True))


def downgrade():
    raise RuntimeError("Keep the additive column; roll back the application, not the schema")
