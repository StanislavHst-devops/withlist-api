"""create initial tables

Revision ID: b53f680d0719
Revises: 
Create Date: 2025-09-16 15:00:26.503970

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b53f680d0719'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'users',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('email', sa.String()),
        sa.Column('full_name', sa.String(), nullable=False),
        sa.Column('hashed_password', sa.String()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index('ix_users_id', 'users', ['id'])
    op.create_index('ix_users_email', 'users', ['email'], unique=True)

    op.create_table(
        'wishlists',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('title', sa.String()),
        sa.Column('description', sa.Text()),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index('ix_wishlists_id', 'wishlists', ['id'])
    op.create_index('ix_wishlists_title', 'wishlists', ['title'])

    op.create_table(
        'wish_items',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('title', sa.String()),
        sa.Column('description', sa.Text()),
        sa.Column('priority', sa.Integer()),
        sa.Column('wishlist_id', sa.Integer(), sa.ForeignKey('wishlists.id')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index('ix_wish_items_id', 'wish_items', ['id'])
    op.create_index('ix_wish_items_title', 'wish_items', ['title'])

    op.create_table(
        'wish_item_statuses',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('item_id', sa.Integer(), sa.ForeignKey('wish_items.id')),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id')),
        sa.Column('marked', sa.Boolean()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index('ix_wish_item_statuses_id', 'wish_item_statuses', ['id'])


def downgrade() -> None:
    op.drop_table('wish_item_statuses')
    op.drop_table('wish_items')
    op.drop_table('wishlists')
    op.drop_table('users')
