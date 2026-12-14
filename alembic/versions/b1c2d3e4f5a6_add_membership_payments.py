"""add membership payments

Revision ID: b1c2d3e4f5a6
Revises: c8e4a6d1f3b7
Create Date: 2026-08-18 00:00:00.000000

Production already has this table: it was created when the membership
feature was deployed outside this repository, and the database is stamped
with this revision. This file recreates that step for new databases and
keeps the migration history in one line.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "b1c2d3e4f5a6"
down_revision: Union[str, Sequence[str], None] = "c8e4a6d1f3b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "membership_payments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("paid_at", sa.Date(), nullable=False),
        sa.Column("expires_at", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_membership_payments_user_id", "membership_payments", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_membership_payments_user_id", table_name="membership_payments")
    op.drop_table("membership_payments")
