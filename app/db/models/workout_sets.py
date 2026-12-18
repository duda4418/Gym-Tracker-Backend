import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.db.database import Base
from app.utils.enums.workouts import SetType


class WorkoutSet(Base):
    __tablename__ = "workout_sets"
    __table_args__ = (
        UniqueConstraint("workout_exercise_id", "set_number", name="uq_workout_set_number"),
        CheckConstraint("duration_seconds > 0", name="ck_workout_sets_duration_positive"),
        CheckConstraint(
            "(incline_value IS NULL) = (incline_unit IS NULL)",
            name="ck_workout_sets_incline_pair",
        ),
        CheckConstraint("incline_unit IN ('percent', 'degrees')", name="ck_workout_sets_incline_unit"),
        CheckConstraint(
            "incline_value >= 0 AND speed_kmh >= 0 AND distance_m >= 0 AND elevation_gain_m >= 0 "
            "AND resistance >= 0 AND level >= 0 AND cadence_rpm >= 0 AND floors >= 0 "
            "AND steps >= 0 AND jumps >= 0",
            name="ck_workout_sets_cardio_non_negative",
        ),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    workout_exercise_id = Column(
        UUID(as_uuid=True),
        ForeignKey("workout_exercises.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    set_number = Column(Integer, nullable=False)
    set_type = Column(Enum(SetType, name="workout_set_type", values_callable=lambda enum: [item.value for item in enum]), nullable=False)
    target_weight = Column(Float, nullable=True)
    target_reps = Column(Integer, nullable=True)
    target_rir = Column(Integer, nullable=True)
    actual_weight = Column(Float, nullable=True)
    actual_reps = Column(Integer, nullable=True)
    actual_rir = Column(Integer, nullable=True)
    completed = Column(Boolean, default=False, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Cardio metrics; all NULL for strength sets. A set's seconds are also kept in actual_reps.
    duration_seconds = Column(Integer, nullable=True)
    incline_value = Column(Numeric(asdecimal=False), nullable=True)
    incline_unit = Column(String, nullable=True)
    speed_kmh = Column(Numeric(asdecimal=False), nullable=True)
    distance_m = Column(Numeric(asdecimal=False), nullable=True)
    elevation_gain_m = Column(Numeric(asdecimal=False), nullable=True)
    resistance = Column(Numeric(asdecimal=False), nullable=True)
    level = Column(Numeric(asdecimal=False), nullable=True)
    cadence_rpm = Column(Integer, nullable=True)
    floors = Column(Integer, nullable=True)
    steps = Column(Integer, nullable=True)
    jumps = Column(Integer, nullable=True)

    workout_exercise = relationship("WorkoutExercise", back_populates="sets")