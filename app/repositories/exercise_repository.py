from uuid import uuid4

from sqlalchemy import and_, exists
from sqlalchemy.orm import Session

from app.db.models.exercises import Exercise
from app.db.models.exercise_secondary_muscles import ExerciseSecondaryMuscle
from app.db.models.user_favourite_exercise import UserFavoriteExercise


class ExerciseRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_all(self) -> list[Exercise]:
        return self.session.query(Exercise).all()

    def list_with_favourite(self, user_id, muscle_id=None) -> list[tuple[Exercise, bool]]:
        """Exercises paired with whether `user_id` likes them, in a single query."""
        if user_id is None:
            query = self.session.query(Exercise)
            if muscle_id is not None:
                query = query.filter(Exercise.muscle_id == muscle_id)
            return [(exercise, False) for exercise in query.all()]

        favourite = exists().where(
            and_(
                UserFavoriteExercise.exercise_id == Exercise.id,
                UserFavoriteExercise.user_id == user_id,
            )
        ).label("favourite")
        query = self.session.query(Exercise, favourite)
        if muscle_id is not None:
            query = query.filter(Exercise.muscle_id == muscle_id)
        return [(exercise, bool(is_favourite)) for exercise, is_favourite in query.all()]

    def get_by_id(self, exercise_id):
        return self.session.query(Exercise).filter_by(id=exercise_id).first()

    def get_by_name(self, name: str):
        return self.session.query(Exercise).filter_by(name=name).first()

    def list_by_primary_muscle(self, muscle_id):
        return self.session.query(Exercise).filter(Exercise.muscle_id == muscle_id).all()

    def create(self, data):
        exercise = Exercise(
            id=uuid4(),
            name=data.name,
            pic=data.pic,
            tips=data.tips,
            equipment=data.equipment,
            exercise_type=data.exercise_type,
            rest_time=data.rest_time,
            favourite=data.favourite,
            muscle_id=data.muscle_id,
        )
        self.session.add(exercise)
        self.session.flush()
        return exercise

    def add_secondary_muscle(self, exercise_id, muscle_id):
        self.session.add(ExerciseSecondaryMuscle(exercise_id=exercise_id, muscle_id=muscle_id))

    def update(self, exercise: Exercise, changes: dict) -> Exercise:
        for field, value in changes.items():
            setattr(exercise, field, value)
        self.session.add(exercise)
        self.session.flush()
        return exercise

    def replace_secondary_muscles(self, exercise_id, muscle_ids) -> None:
        self.session.query(ExerciseSecondaryMuscle).filter_by(exercise_id=exercise_id).delete()
        for muscle_id in dict.fromkeys(muscle_ids):
            self.add_secondary_muscle(exercise_id, muscle_id)
        self.session.flush()

    def list_secondary_links(self, exercise_id):
        return (
            self.session.query(ExerciseSecondaryMuscle)
            .filter(ExerciseSecondaryMuscle.exercise_id == exercise_id)
            .all()
        )
