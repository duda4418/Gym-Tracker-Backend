"""add membership payments and rename exercise types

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

    # Exercise types as production has them since this revision:
    # 'body weight' -> 'body_weight', plus 'timer' for duration-based catalog types.
    op.drop_constraint("ck_exercises_exercise_type", "exercises", type_="check")
    op.execute("UPDATE exercises SET exercise_type = 'body_weight' WHERE exercise_type = 'body weight'")
    op.execute(
        "UPDATE exercises SET exercise_type = 'timer' "
        "WHERE type IN ('duration', 'distance_duration', 'floors_duration', 'steps_duration')"
    )
    op.execute("UPDATE exercises SET exercise_type = 'negative' WHERE type = 'bodyweight_assisted'")
    op.create_check_constraint(
        "ck_exercises_exercise_type",
        "exercises",
        "exercise_type IN ('body_weight', 'weighted', 'negative', 'timer')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_exercises_exercise_type", "exercises", type_="check")
    op.execute("UPDATE exercises SET exercise_type = 'body weight' WHERE exercise_type IN ('body_weight', 'timer')")
    op.create_check_constraint(
        "ck_exercises_exercise_type",
        "exercises",
        "exercise_type IN ('body weight', 'weighted', 'negative')",
    )
    op.drop_index("ix_membership_payments_user_id", table_name="membership_payments")
    op.drop_table("membership_payments")
