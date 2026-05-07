from sqlalchemy import Column, Integer, String, Float, DateTime, Text, Boolean
from sqlalchemy.sql import func
from app.database import Base

class MatchRequest(Base):
    __tablename__ = "match_requests"
    id = Column(Integer, primary_key=True, index=True)
    learner_id = Column(Integer, nullable=False)
    tutor_id = Column(Integer, nullable=False)
    subject = Column(String, nullable=True)
    match_type = Column(String, nullable=True)
    compatibility_score = Column(Float, nullable=True)
    status = Column(String, default="pending")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class Session(Base):
    __tablename__ = "sessions"
    id = Column(Integer, primary_key=True, index=True)
    learner_id = Column(Integer, nullable=False)
    tutor_id = Column(Integer, nullable=False)
    subject = Column(String, nullable=True)
    scheduled_time = Column(DateTime, nullable=True)
    format = Column(String, nullable=True)
    status = Column(String, default="upcoming")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class Payment(Base):
    __tablename__ = "payments"
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, nullable=False)
    tutor_id = Column(Integer, nullable=False)
    learner_id = Column(Integer, nullable=False)
    amount = Column(Float, nullable=False)
    status = Column(String, default="pending")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class Message(Base):
    __tablename__ = "messages"
    id = Column(Integer, primary_key=True, index=True)
    sender_id = Column(Integer, nullable=False)
    receiver_id = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class Material(Base):
    __tablename__ = "materials"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False)
    filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    course = Column(String, nullable=True)
    is_indexed = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class Dispute(Base):
    __tablename__ = "disputes"
    id = Column(Integer, primary_key=True, index=True)
    filed_by = Column(Integer, nullable=False)       # user_id of filer
    learner_id = Column(Integer, nullable=False)
    tutor_id = Column(Integer, nullable=False)
    dispute_type = Column(String, nullable=False)    # No-show, Payment, Conduct, Other
    description = Column(Text, nullable=False)
    status = Column(String, default="open")          # open, resolved
    resolution_note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    resolved_at = Column(DateTime(timezone=True), nullable=True)

class SupportConversation(Base):
    __tablename__ = "support_conversations"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False)
    status = Column(String, default="open")        # open, escalated, resolved
    dispute_id = Column(Integer, nullable=True)    # set if opened from disputes page
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class SupportMessage(Base):
    __tablename__ = "support_messages"
    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, nullable=False)
    sender = Column(String, nullable=False)        # "user", "ai", "admin"
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())