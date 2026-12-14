from uuid import UUID

from typing import Annotated

from pydantic import BaseModel, Field, StrictInt


class UserResponse(BaseModel):
    id: UUID
    email: str
    name: str | None = None
    profile_pic: str | None = None


class AuthenticatedUser(UserResponse):
    pass


class RestDaysResponse(BaseModel):
    dates: list[str]
    weekdays: list[int]


class RestWeekdaysUpdate(BaseModel):
    weekdays: list[Annotated[StrictInt, Field(ge=0, le=6)]]

