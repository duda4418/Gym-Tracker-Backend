import re
from datetime import date

from fastapi import HTTPException

from app.repositories.rest_day_repository import RestDayRepository
from app.schemas.users import RestDaysResponse

_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_rest_date(value: str) -> date:
    """Parse a calendar day given as YYYY-MM-DD, with no timezone conversion."""
    if not _DATE_PATTERN.match(value):
        raise HTTPException(status_code=400, detail="Date must be YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise HTTPException(status_code=400, detail="Date must be a valid YYYY-MM-DD day") from None


class RestDayService:
    def __init__(self, rest_day_repo: RestDayRepository) -> None:
        self.rest_day_repo = rest_day_repo

    def _response(self, user_id) -> RestDaysResponse:
        return RestDaysResponse(
            dates=[rest_date.isoformat() for rest_date in self.rest_day_repo.list_dates(user_id)],
            weekdays=sorted(set(self.rest_day_repo.get_weekdays(user_id))),
        )

    async def get_rest_days(self, user_id) -> RestDaysResponse:
        return self._response(user_id)

    async def add_rest_date(self, user_id, value: str) -> None:
        self.rest_day_repo.add_date(user_id, parse_rest_date(value))

    async def remove_rest_date(self, user_id, value: str) -> None:
        self.rest_day_repo.remove_date(user_id, parse_rest_date(value))

    async def set_rest_weekdays(self, user_id, weekdays: list[int]) -> RestDaysResponse:
        self.rest_day_repo.set_weekdays(user_id, sorted(set(weekdays)))
        return self._response(user_id)
