"""add cardio fields to exercises and cardio metrics to sets

Additive only: new nullable columns and constraints. Existing workout sets are
not rewritten; cardio logged before this keeps its seconds in actual_reps.

Revision ID: d4f7a2c9e1b3
Revises: b5f1c7e2a9d4
Create Date: 2026-12-18 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "d4f7a2c9e1b3"
down_revision: Union[str, Sequence[str], None] = "b5f1c7e2a9d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Keyed by exercises.catalog_id. Kept in step with app/uploads/exercises.json by
# test_cardio_fields_migration_matches_catalog; the seed fills fresh databases from the JSON.
CARDIO_FIELDS_BY_CATALOG_ID: dict[str, list[str]] = {
    "243710DE": ["incline", "speed"],  # Treadmill
    "33EDD7DB": ["speed", "distance"],  # Walking
    "AC1BB830": ["speed", "distance"],  # Running
    "9283BABA": ["distance", "speed"],  # Sprints
    "1C34A172": ["distance", "elevation_gain"],  # Hiking
    "D8F7F851": ["resistance", "speed", "distance"],  # Cycling
    "213AB238": ["resistance", "speed", "distance"],  # Spinning
    "43573BB8": ["cadence", "distance"],  # Air Bike
    "3303376C": ["resistance", "incline"],  # Elliptical Trainer
    "0222DB42": ["resistance", "distance"],  # Rowing Machine
    "4377A52B": ["level", "floors"],  # Stair Machine (Floors)
    "4377A52C": ["level", "steps"],  # Stair Machine (Steps)
    "B60A678F": ["distance"],  # Swimming
    "24A809EF": ["distance"],  # Skating
    "84325755": ["distance"],  # Skiing
    "911A58D3": ["distance"],  # Snowboarding
    "040BA2E3": ["jumps"],  # Jump Rope
    "5E0DDACE": [],  # Aerobics
    "084A67CA": [],  # Battle Ropes
    "A0D8FA1B": [],  # Boxing
    "E23F1F2B": [],  # Climbing
    "023947AB": [],  # HIIT
}

DECIMAL_COLUMNS = ("incline_value", "speed_kmh", "distance_m", "elevation_gain_m", "resistance", "level")
INTEGER_COLUMNS = ("duration_seconds", "cadence_rpm", "floors", "steps", "jumps")

SET_CONSTRAINTS = {
    "ck_workout_sets_duration_positive": "duration_seconds > 0",
    "ck_workout_sets_incline_pair": "(incline_value IS NULL) = (incline_unit IS NULL)",
    "ck_workout_sets_incline_unit": "incline_unit IN ('percent', 'degrees')",
    "ck_workout_sets_cardio_non_negative": (
        "incline_value >= 0 AND speed_kmh >= 0 AND distance_m >= 0 AND elevation_gain_m >= 0 "
        "AND resistance >= 0 AND level >= 0 AND cadence_rpm >= 0 AND floors >= 0 "
        "AND steps >= 0 AND jumps >= 0"
    ),
}


def upgrade() -> None:
    op.add_column("exercises", sa.Column("cardio_fields", postgresql.ARRAY(sa.Text()), nullable=True))
    op.create_check_constraint(
        "ck_exercises_cardio_fields",
        "exercises",
        "cardio_fields <@ ARRAY['incline', 'speed', 'distance', 'elevation_gain', 'resistance', "
        "'level', 'cadence', 'floors', 'steps', 'jumps']::text[]",
    )
    exercises = sa.table(
        "exercises",
        sa.column("catalog_id", sa.String()),
        sa.column("cardio_fields", postgresql.ARRAY(sa.Text())),
    )
    for catalog_id, fields in CARDIO_FIELDS_BY_CATALOG_ID.items():
        op.execute(
            exercises.update()
            .where(exercises.c.catalog_id == catalog_id)
            .values(cardio_fields=sa.cast(sa.literal(fields, postgresql.ARRAY(sa.Text())), postgresql.ARRAY(sa.Text())))
        )

    for column in INTEGER_COLUMNS:
        op.add_column("workout_sets", sa.Column(column, sa.Integer(), nullable=True))
    for column in DECIMAL_COLUMNS:
        op.add_column("workout_sets", sa.Column(column, sa.Numeric(), nullable=True))
    op.add_column("workout_sets", sa.Column("incline_unit", sa.String(), nullable=True))
    for name, condition in SET_CONSTRAINTS.items():
        op.create_check_constraint(name, "workout_sets", condition)


def downgrade() -> None:
    for name in SET_CONSTRAINTS:
        op.drop_constraint(name, "workout_sets", type_="check")
    op.drop_column("workout_sets", "incline_unit")
    for column in reversed(DECIMAL_COLUMNS):
        op.drop_column("workout_sets", column)
    for column in reversed(INTEGER_COLUMNS):
        op.drop_column("workout_sets", column)
    op.drop_constraint("ck_exercises_cardio_fields", "exercises", type_="check")
    op.drop_column("exercises", "cardio_fields")
