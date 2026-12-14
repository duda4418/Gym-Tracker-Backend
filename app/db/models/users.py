import uuid
from sqlalchemy import Column, DateTime, Integer, LargeBinary, String, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.db.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    auth_id = Column(String, unique=True, nullable=False)
    email = Column(String, unique=True, nullable=False)
    name = Column(String, nullable=True)
    qr_code = Column(String, nullable=True)
    qr_code_data = Column(LargeBinary, nullable=True)
    qr_code_content_type = Column(String, nullable=True)
    profile_pic_data = Column(LargeBinary, nullable=True)
    profile_pic_content_type = Column(String, nullable=True)
    password_hash = Column(String, nullable=False)
    refresh_token_hash = Column(String, nullable=True)
    refresh_token_expires_at = Column(DateTime(timezone=True), nullable=True)
    rest_weekdays = Column(ARRAY(Integer), nullable=False, default=list, server_default=text("'{}'"))

    workout_sessions = relationship("WorkoutSession", back_populates="user", cascade="all, delete-orphan")
    splits = relationship("Split", back_populates="user", cascade="all, delete-orphan")
    favorite_exercises = relationship("UserFavoriteExercise", back_populates="user", cascade="all, delete-orphan")
