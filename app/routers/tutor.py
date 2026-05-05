from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.database import get_db
from app.models.user import User
from app.models.session import MatchRequest, Session as SessionModel, Payment
from pydantic import BaseModel
from typing import Optional, List
import os
import json

router = APIRouter(prefix="/tutor", tags=["tutor"])
bearer = HTTPBearer()
SECRET_KEY = os.getenv("SECRET_KEY", "secret")
ALGORITHM = os.getenv("ALGORITHM", "HS256")

def get_current_user_id(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        return int(payload.get("sub"))
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

@router.get("/dashboard")
def get_tutor_dashboard(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    pending_requests = db.query(MatchRequest).filter(
        MatchRequest.tutor_id == user_id,
        MatchRequest.status == "pending"
    ).count()
    sessions_completed = db.query(SessionModel).filter(
        SessionModel.tutor_id == user_id,
        SessionModel.status == "completed"
    ).count()
    total_earned = db.query(Payment).filter(
        Payment.tutor_id == user_id,
        Payment.status == "paid"
    ).all()
    earnings = sum(p.amount for p in total_earned)

    # Incoming match requests
    incoming = db.query(MatchRequest).filter(
        MatchRequest.tutor_id == user_id,
        MatchRequest.status == "pending"
    ).limit(3).all()

    request_details = []
    for r in incoming:
        learner = db.query(User).filter(User.id == r.learner_id).first()
        if learner:
            request_details.append({
                "id": r.id,
                "name": f"{learner.first_name} {learner.last_name}",
                "initials": f"{learner.first_name[0]}{learner.last_name[0]}".upper(),
                "subject": r.subject,
                "type": r.match_type,
                "score": r.compatibility_score
            })

    # Upcoming sessions
    upcoming = db.query(SessionModel).filter(
        SessionModel.tutor_id == user_id,
        SessionModel.status == "upcoming"
    ).order_by(SessionModel.scheduled_time).limit(3).all()

    session_details = []
    for s in upcoming:
        learner = db.query(User).filter(User.id == s.learner_id).first()
        session_details.append({
            "id": s.id,
            "learnerName": f"{learner.first_name} {learner.last_name}" if learner else "Unknown",
            "subject": s.subject,
            "date": s.scheduled_time.strftime("%b %d") if s.scheduled_time else "—",
            "time": s.scheduled_time.strftime("%I:%M %p").lstrip("0") if s.scheduled_time else "—",
            "format": s.format,
            "status": s.status
        })

    return {
        "user": {
            "id": user.id,
            "firstName": user.first_name,
            "lastName": user.last_name,
            "isVerified": user.is_verified_tutor
        },
        "stats": {
            "totalEarned": earnings,
            "sessionsCompleted": sessions_completed,
            "pendingRequests": pending_requests,
            "rating": 4.8,
            "acceptanceRate": 91
        },
        "requests": request_details,
        "upcomingSessions": session_details
    }

@router.get("/sessions")
def get_tutor_sessions(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    sessions = db.query(SessionModel).filter(
        SessionModel.tutor_id == user_id
    ).order_by(SessionModel.scheduled_time.desc()).all()

    result = []
    for s in sessions:
        learner = db.query(User).filter(User.id == s.learner_id).first()
        if learner:
            name = f"{learner.first_name} {learner.last_name}"
            initials = f"{learner.first_name[0]}{learner.last_name[0]}".upper()
        else:
            name = "Unknown"
            initials = "?"

        # Format scheduled_time
        if s.scheduled_time:
            date_str = s.scheduled_time.strftime("%b %d")
            time_str = s.scheduled_time.strftime("%I:%M %p").lstrip("0")
        else:
            date_str = "—"
            time_str = "—"

        result.append({
            "id": s.id,
            "learnerId": s.learner_id,
            "name": name,
            "initials": initials,
            "course": s.subject or "General",
            "date": date_str,
            "time": time_str,
            "format": s.format or "Online",
            "status": s.status
        })

    return {"sessions": result}

@router.get("/earnings")
def get_tutor_earnings(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    payments = db.query(Payment).filter(
        Payment.tutor_id == user_id
    ).order_by(Payment.created_at.desc()).all()

    total_earned = sum(p.amount for p in payments if p.status == "paid")
    pending = sum(p.amount for p in payments if p.status == "pending")
    paid_out = sum(p.amount for p in payments if p.status == "paid")

    transactions = []
    for p in payments:
        learner = db.query(User).filter(User.id == p.learner_id).first()
        session = db.query(SessionModel).filter(SessionModel.id == p.session_id).first()
        transactions.append({
            "id": p.id,
            "learner": f"{learner.first_name} {learner.last_name}" if learner else "Unknown",
            "course": session.subject if session else "General",
            "date": p.created_at.strftime("%b %d") if p.created_at else "—",
            "amount": f"₦{int(p.amount):,}",
            "status": p.status
        })

    return {
        "stats": {
            "totalEarned": total_earned,
            "pending": pending,
            "paidOut": paid_out
        },
        "transactions": transactions
    } 

@router.get("/learners")
def get_tutor_learners(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    # Find all learners who have had sessions with this tutor
    sessions = db.query(SessionModel).filter(
        SessionModel.tutor_id == user_id
    ).all()

    learner_ids = list(set(s.learner_id for s in sessions))
    result = []

    for lid in learner_ids:
        learner = db.query(User).filter(User.id == lid).first()
        if not learner:
            continue
        learner_sessions = [s for s in sessions if s.learner_id == lid]
        completed = sum(1 for s in learner_sessions if s.status == "completed")
        total = len(learner_sessions)
        progress = round((completed / total) * 100) if total > 0 else 0

        result.append({
            "id": lid,
            "name": f"{learner.first_name} {learner.last_name}",
            "initials": f"{learner.first_name[0]}{learner.last_name[0]}".upper(),
            "email": learner.email,
            "department": learner.department or "—",
            "totalSessions": total,
            "completedSessions": completed,
            "progress": progress
        })

    return {"learners": result}



class TutorProfileEditRequest(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    department: Optional[str] = None
    year: Optional[str] = None
    session_format: Optional[str] = None
    availability: Optional[List[str]] = None
    expertise: Optional[List[str]] = None

@router.get("/profile/full")
def get_tutor_full_profile(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "id": user.id,
        "firstName": user.first_name,
        "lastName": user.last_name,
        "email": user.email,
        "role": user.role,
        "isVerifiedTutor": user.is_verified_tutor,
        "department": user.department or "",
        "year": user.year or "",
        "sessionFormat": user.session_format or "",
        "availability": json.loads(user.availability) if user.availability else [],
        "expertise": json.loads(user.expertise) if user.expertise else []
    }

@router.put("/profile/edit")
def edit_tutor_profile(
    body: TutorProfileEditRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if body.first_name is not None: user.first_name = body.first_name
    if body.last_name is not None: user.last_name = body.last_name
    if body.department is not None: user.department = body.department
    if body.year is not None: user.year = body.year
    if body.session_format is not None: user.session_format = body.session_format
    if body.availability is not None: user.availability = json.dumps(body.availability)
    if body.expertise is not None: user.expertise = json.dumps(body.expertise)
    db.commit()
    db.refresh(user)
    return {
        "message": "Profile updated",
        "user": {
            "id": user.id,
            "firstName": user.first_name,
            "lastName": user.last_name,
            "email": user.email,
            "role": user.role,
            "isVerifiedTutor": user.is_verified_tutor,
            "department": user.department or "",
            "year": user.year or "",
            "sessionFormat": user.session_format or "",
            "availability": json.loads(user.availability) if user.availability else [],
            "expertise": json.loads(user.expertise) if user.expertise else []
        }
    }