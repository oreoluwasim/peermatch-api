from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.database import get_db
from app.models.user import User
from app.models.session import MatchRequest, Session as SessionModel
from app.services.matching import compute_compatibility
from pydantic import BaseModel
from typing import Optional, List
import json, os

router = APIRouter(prefix="/learner", tags=["learner"])
bearer = HTTPBearer()
SECRET_KEY = os.getenv("SECRET_KEY", "secret")
ALGORITHM = os.getenv("ALGORITHM", "HS256")

def get_current_user_id(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        return int(payload.get("sub"))
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

class ProfileUpdate(BaseModel):
    department: Optional[str] = None
    year: Optional[str] = None
    gpa: Optional[float] = None
    learning_style: Optional[str] = None
    study_pace: Optional[str] = None
    session_format: Optional[str] = None
    availability: Optional[List[str]] = None
    courses: Optional[List[str]] = None

class ProfileEditRequest(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    department: Optional[str] = None
    year: Optional[str] = None
    gpa: Optional[float] = None
    learning_style: Optional[str] = None
    study_pace: Optional[str] = None
    session_format: Optional[str] = None
    availability: Optional[List[str]] = None
    courses: Optional[List[str]] = None

class BookSessionRequest(BaseModel):
    tutor_id: int
    subject: Optional[str] = None
    scheduled_time: str
    format: str

@router.get("/dashboard")
def get_dashboard(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Matches where this user sent the request
    sent_matches = db.query(MatchRequest).filter(
        MatchRequest.learner_id == user_id,
        MatchRequest.status == "accepted"
    ).all()

    # Matches where this user received a study partner request
    received_matches = db.query(MatchRequest).filter(
        MatchRequest.tutor_id == user_id,
        MatchRequest.match_type == "study_partner",
        MatchRequest.status == "accepted"
    ).all()

    # Pending count — both directions
    pending_sent = db.query(MatchRequest).filter(
        MatchRequest.learner_id == user_id,
        MatchRequest.status == "pending"
    ).count()
    pending_received = db.query(MatchRequest).filter(
        MatchRequest.tutor_id == user_id,
        MatchRequest.match_type == "study_partner",
        MatchRequest.status == "pending"
    ).count()
    pending_count = pending_sent + pending_received

    sessions_completed = db.query(SessionModel).filter(
        SessionModel.learner_id == user_id,
        SessionModel.status == "completed"
    ).count()

    upcoming = db.query(SessionModel).filter(
        SessionModel.learner_id == user_id,
        SessionModel.status == "upcoming"
    ).limit(3).all()

    match_details = []

    # Sent matches — other user is tutor_id
    for m in sent_matches:
        other = db.query(User).filter(User.id == m.tutor_id).first()
        if other:
            live_score = compute_compatibility(user, other)
            match_details.append({
                "id": m.id,
                "name": f"{other.first_name} {other.last_name}",
                "initials": f"{other.first_name[0]}{other.last_name[0]}",
                "subject": m.subject,
                "type": m.match_type,
                "compatibilityScore": live_score,
                "status": m.status
            })

    # Received study partner matches — other user is learner_id
    for m in received_matches:
        other = db.query(User).filter(User.id == m.learner_id).first()
        if other:
            live_score = compute_compatibility(user, other)
            match_details.append({
                "id": m.id,
                "name": f"{other.first_name} {other.last_name}",
                "initials": f"{other.first_name[0]}{other.last_name[0]}",
                "subject": m.subject,
                "type": m.match_type,
                "compatibilityScore": live_score,
                "status": m.status
            })

    session_details = []
    for s in upcoming:
        tutor = db.query(User).filter(User.id == s.tutor_id).first()
        session_details.append({
            "id": s.id,
            "tutorName": f"{tutor.first_name} {tutor.last_name}" if tutor else "Unknown",
            "subject": s.subject,
            "scheduledTime": str(s.scheduled_time),
            "format": s.format,
            "status": s.status
        })

    avg_score = 0
    if match_details:
        scores = [m["compatibilityScore"] for m in match_details if m["compatibilityScore"]]
        avg_score = round(sum(scores) / len(scores), 1) if scores else 0

    return {
        "user": {
            "id": user.id,
            "firstName": user.first_name,
            "lastName": user.last_name,
            "email": user.email,
            "role": user.role
        },
        "stats": {
            "activeMatches": len(match_details),
            "sessionsCompleted": sessions_completed,
            "aiQueries": 0,
            "avgScore": avg_score
        },
        "pendingRequests": pending_count,
        "upcomingSessions": session_details,
        "matches": match_details
    }

@router.put("/profile")
def update_profile(
    body: ProfileUpdate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if body.department: user.department = body.department
    if body.year: user.year = body.year
    if body.gpa: user.gpa = body.gpa
    if body.learning_style: user.learning_style = body.learning_style
    if body.study_pace: user.study_pace = body.study_pace
    if body.session_format: user.session_format = body.session_format
    if body.availability: user.availability = json.dumps(body.availability)
    if body.courses: user.courses = json.dumps(body.courses)
    db.commit()
    return {"message": "Profile updated successfully"}

@router.get("/profile-status")
def get_profile_status(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    required = [
        user.department, user.year, user.courses,
        user.learning_style, user.study_pace,
        user.session_format, user.availability
    ]
    filled = sum(1 for f in required if f)
    is_complete = filled >= 4
    return {
        "isComplete": is_complete,
        "filledFields": filled,
        "totalFields": len(required),
        "completionPct": round((filled / len(required)) * 100)
    }

@router.get("/profile/full")
def get_full_profile(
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
        "department": user.department or "",
        "year": user.year or "",
        "gpa": user.gpa or "",
        "learningStyle": user.learning_style or "",
        "studyPace": user.study_pace or "",
        "sessionFormat": user.session_format or "",
        "availability": json.loads(user.availability) if user.availability else [],
        "courses": json.loads(user.courses) if user.courses else []
    }

@router.put("/profile/edit")
def edit_profile(
    body: ProfileEditRequest,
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
    if body.gpa is not None: user.gpa = body.gpa
    if body.learning_style is not None: user.learning_style = body.learning_style
    if body.study_pace is not None: user.study_pace = body.study_pace
    if body.session_format is not None: user.session_format = body.session_format
    if body.availability is not None: user.availability = json.dumps(body.availability)
    if body.courses is not None: user.courses = json.dumps(body.courses)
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
            "department": user.department or "",
            "year": user.year or "",
            "gpa": user.gpa or "",
            "learningStyle": user.learning_style or "",
            "studyPace": user.study_pace or "",
            "sessionFormat": user.session_format or "",
            "availability": json.loads(user.availability) if user.availability else [],
            "courses": json.loads(user.courses) if user.courses else []
        }
    }

from datetime import datetime

@router.post("/sessions/book")
def book_session(
    body: BookSessionRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    try:
        scheduled = datetime.fromisoformat(body.scheduled_time)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid date format")
    session = SessionModel(
        learner_id=user_id,
        tutor_id=body.tutor_id,
        subject=body.subject,
        scheduled_time=scheduled,
        format=body.format,
        status="upcoming"
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return {"message": "Session booked", "session_id": session.id}

@router.get("/sessions/book-options")
def get_book_options(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    sent = db.query(MatchRequest).filter(
        MatchRequest.learner_id == user_id,
        MatchRequest.status == "accepted"
    ).all()

    received = db.query(MatchRequest).filter(
        MatchRequest.tutor_id == user_id,
        MatchRequest.match_type == "study_partner",
        MatchRequest.status == "accepted"
    ).all()

    results = []

    for m in sent:
        peer = db.query(User).filter(User.id == m.tutor_id).first()
        if peer:
            results.append({
                "id": peer.id,
                "name": f"{peer.first_name} {peer.last_name}",
                "role": peer.role,
                "match_type": m.match_type,
                "expertise": getattr(peer, "expertise", None),
                "courses": peer.courses or None,
            })

    for m in received:
        peer = db.query(User).filter(User.id == m.learner_id).first()
        if peer:
            results.append({
                "id": peer.id,
                "name": f"{peer.first_name} {peer.last_name}",
                "role": peer.role,
                "match_type": m.match_type,
                "expertise": getattr(peer, "expertise", None),
                "courses": peer.courses or None,
            })

    return results

@router.get("/sessions")
def get_sessions(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    sessions = db.query(SessionModel).filter(
        SessionModel.learner_id == user_id
    ).order_by(SessionModel.scheduled_time).all()

    result = []
    for s in sessions:
        tutor = db.query(User).filter(User.id == s.tutor_id).first()
        result.append({
            "id": s.id,
            "tutorId": s.tutor_id,
            "tutorName": f"{tutor.first_name} {tutor.last_name}" if tutor else "Unknown",
            "subject": s.subject,
            "scheduledTime": str(s.scheduled_time),
            "format": s.format,
            "status": s.status
        })
    return {"sessions": result}