from uuid import uuid4

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models.user_favourite_exercise import UserFavoriteExercise


class FavoriteRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_user_and_exercise(self, user_id, exercise_id):
        return self.session.query(UserFavoriteExercise).filter_by(user_id=user_id, exercise_id=exercise_id).first()

    def list_for_user(self, user_id):
        return self.session.query(UserFavoriteExercise).filter_by(user_id=user_id).all()

    def add(self, user_id, exercise_id, commit: bool = True) -> None:
        """Insert the like unless it already exists; safe under concurrent requests."""
        statement = (
            insert(UserFavoriteExercise)
            .values(id=uuid4(), user_id=user_id, exercise_id=exercise_id)
            .on_conflict_do_nothing(index_elements=["user_id", "exercise_id"])
        )
        self.session.execute(statement)
        if commit:
            self.session.commit()

    def remove(self, user_id, exercise_id, commit: bool = True) -> None:
        self.session.query(UserFavoriteExercise).filter_by(
            user_id=user_id, exercise_id=exercise_id
        ).delete(synchronize_session=False)
        if commit:
            self.session.commit()
