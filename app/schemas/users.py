from uuid import UUID

from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StrictInt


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



class MembershipPaymentCreate(BaseModel):
    paid_at: date


class MembershipPaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    paid_at: date
    expires_at: date
    created_at: datetime
