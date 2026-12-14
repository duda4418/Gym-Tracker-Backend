from sqlalchemy import Column, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.db.database import Base


class SplitDefaultExercise(Base):
    __tablename__ = "split_default_exercises"
    __table_args__ = (
        UniqueConstraint("split_id", "exercise_id", name="uq_split_default_exercise"),
    )

    split_id = Column(UUID(as_uuid=True), ForeignKey("splits.id", ondelete="CASCADE"), primary_key=True)
    position = Column(Integer, primary_key=True)
    exercise_id = Column(
        UUID(as_uuid=True),
        ForeignKey("exercises.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    split = relationship("Split", back_populates="default_exercises")
