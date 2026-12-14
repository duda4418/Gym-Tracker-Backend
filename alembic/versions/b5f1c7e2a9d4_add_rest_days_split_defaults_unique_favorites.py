"""add rest days, split default exercises and unique favorites

Revision ID: b5f1c7e2a9d4
Revises: c8e4a6d1f3b7
Create Date: 2026-12-14 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "b5f1c7e2a9d4"
down_revision: Union[str, Sequence[str], None] = "c8e4a6d1f3b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "rest_weekdays",
            postgresql.ARRAY(sa.Integer()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
    )

    op.create_table(
        "user_rest_dates",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rest_date", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "rest_date"),
    )

    op.create_table(
        "split_default_exercises",
        sa.Column("split_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("exercise_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["split_id"], ["splits.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["exercise_id"], ["exercises.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("split_id", "position"),
        sa.UniqueConstraint("split_id", "exercise_id", name="uq_split_default_exercise"),
    )
    op.create_index(
        "ix_split_default_exercises_exercise_id",
        "split_default_exercises",
        ["exercise_id"],
    )

    # Keep one favorite row per (user, exercise) before enforcing uniqueness.
    op.execute(
        """
        DELETE FROM user_favorite_exercises AS duplicate
        USING user_favorite_exercises AS kept
        WHERE duplicate.user_id = kept.user_id
          AND duplicate.exercise_id = kept.exercise_id
          AND duplicate.id > kept.id
        """
    )
    op.create_unique_constraint(
        "uq_user_favorite_exercise",
        "user_favorite_exercises",
        ["user_id", "exercise_id"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_user_favorite_exercise", "user_favorite_exercises", type_="unique")
    op.drop_index("ix_split_default_exercises_exercise_id", table_name="split_default_exercises")
    op.drop_table("split_default_exercises")
    op.drop_table("user_rest_dates")
    op.drop_column("users", "rest_weekdays")
