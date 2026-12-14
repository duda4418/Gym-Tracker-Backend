from datetime import date

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models.user_rest_date import UserRestDate
from app.db.models.users import User


class RestDayRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_dates(self, user_id) -> list[date]:
        rows = (
            self.session.query(UserRestDate.rest_date)
            .filter(UserRestDate.user_id == user_id)
            .order_by(UserRestDate.rest_date)
            .all()
        )
        return [row[0] for row in rows]

    def get_weekdays(self, user_id) -> list[int]:
        weekdays = self.session.query(User.rest_weekdays).filter(User.id == user_id).scalar()
        return list(weekdays or [])

    def add_date(self, user_id, rest_date: date) -> None:
        statement = (
            insert(UserRestDate)
            .values(user_id=user_id, rest_date=rest_date)
            .on_conflict_do_nothing(index_elements=["user_id", "rest_date"])
        )
        self.session.execute(statement)
        self.session.commit()

    def remove_date(self, user_id, rest_date: date) -> None:
        self.session.query(UserRestDate).filter(
            UserRestDate.user_id == user_id,
            UserRestDate.rest_date == rest_date,
        ).delete(synchronize_session=False)
        self.session.commit()

    def set_weekdays(self, user_id, weekdays: list[int]) -> None:
        self.session.query(User).filter(User.id == user_id).update(
            {User.rest_weekdays: weekdays}, synchronize_session=False
        )
        self.session.commit()
