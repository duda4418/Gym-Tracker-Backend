from sqlalchemy import Column, Date, ForeignKey
from sqlalchemy.dialects.postgresql import UUID

from app.db.database import Base


class UserRestDate(Base):
    __tablename__ = "user_rest_dates"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    rest_date = Column(Date, primary_key=True)
