from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text
from sqlalchemy.sql import func
from app.database import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    student_id = Column(String, unique=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(String, nullable=False)  # learner or tutor
    department = Column(String, nullable=True)
    year = Column(String, nullable=True)
    gpa = Column(Float, nullable=True)
    learning_style = Column(String, nullable=True)
    study_pace = Column(String, nullable=True)
    session_format = Column(String, nullable=True)
    availability = Column(Text, nullable=True)
    courses = Column(Text, nullable=True)
    expertise = Column(Text, nullable=True)
    is_verified_tutor = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class TutorVerification(Base):
    __tablename__ = "tutor_verifications"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False)
    credential_file = Column(String, nullable=True)
    credential_file_2 = Column(String, nullable=True)   
    declaration = Column(Text, nullable=True)     
    subjects = Column(Text, nullable=True)
    status = Column(String, default="pending")
    submitted_at = Column(DateTime(timezone=True), server_default=func.now())