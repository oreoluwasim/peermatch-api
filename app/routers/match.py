from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.database import get_db
from app.models.session import MatchRequest
from app.services.matching import get_ranked_matches, get_ranked_study_partners
from pydantic import BaseModel
from typing import Optional
import os

router = APIRouter(prefix="/match", tags=["match"])
bearer = HTTPBearer()
SECRET_KEY = os.getenv("SECRET_KEY", "secret")
ALGORITHM = os.getenv("ALGORITHM", "HS256")

def get_current_user_id(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        return int(payload.get("sub"))
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

class MatchRequestBody(BaseModel):
    subject: Optional[str] = None
    match_type: Optional[str] = "tutoring"

@router.get("/results")
def get_matches(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    # Get existing pending requests from this user
    existing_requests = db.query(MatchRequest).filter(
        MatchRequest.learner_id == user_id,
        MatchRequest.status.in_(["pending", "accepted"])
    ).all()
    already_requested_ids = {r.tutor_id: r.status for r in existing_requests}

    # Get ranked tutors
    tutor_matches = get_ranked_matches(user_id, db)
    for m in tutor_matches:
        m["match_type"] = "tutoring"
        status = already_requested_ids.get(m["tutor_id"])
        m["already_requested"] = status is not None
        m["request_status"] = status  # "pending", "accepted", or None

    # Get ranked study partners
    partner_matches = get_ranked_study_partners(user_id, db)
    for m in partner_matches:
        status = already_requested_ids.get(m["tutor_id"])
        m["already_requested"] = status is not None
        m["request_status"] = status

    all_matches = tutor_matches + partner_matches
    return {"matches": all_matches, "total": len(all_matches)}

@router.post("/request/{tutor_id}")
def request_match(
    tutor_id: int,
    body: MatchRequestBody,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    existing = db.query(MatchRequest).filter(
        MatchRequest.learner_id == user_id,
        MatchRequest.tutor_id == tutor_id,
        MatchRequest.status == "pending"
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Match request already sent")

    match = MatchRequest(
        learner_id=user_id,
        tutor_id=tutor_id,
        subject=body.subject,
        match_type=body.match_type,
        status="pending"
    )
    db.add(match)
    db.commit()
    db.refresh(match)
    return {"message": "Match request sent", "match_id": match.id}

@router.get("/requests/incoming")
def get_incoming_requests(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    from app.models.user import User
    requests = db.query(MatchRequest).filter(
        MatchRequest.tutor_id == user_id,
        MatchRequest.status == "pending"
    ).all()

    result = []
    for r in requests:
        learner = db.query(User).filter(User.id == r.learner_id).first()
        if learner:
            name = f"{learner.first_name} {learner.last_name}"
            initials = f"{learner.first_name[0]}{learner.last_name[0]}".upper()
            result.append({
                "id": r.id,
                "learner_id": r.learner_id,
                "name": name,
                "initials": initials,
                "subject": r.subject or "General",
                "match_type": r.match_type or "tutoring",
                "department": learner.department or "—",
                "year": learner.year or "—",
                "status": r.status,
                "createdAt": str(r.created_at) if hasattr(r, 'created_at') else ""
            })
    return {"requests": result}

@router.put("/request/{match_id}/respond")
def respond_to_match(
    match_id: int,
    action: str,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    match = db.query(MatchRequest).filter(MatchRequest.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match request not found")
    match.status = "accepted" if action == "accept" else "declined"
    db.commit()
    return {"message": f"Match {match.status}"}

@router.get("/requests/incoming-learner")
def get_incoming_learner_requests(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    from app.models.user import User
    # Find study partner requests sent TO this learner
    requests = db.query(MatchRequest).filter(
        MatchRequest.tutor_id == user_id,
        MatchRequest.match_type == "study_partner",
        MatchRequest.status == "pending"
    ).all()

    result = []
    for r in requests:
        sender = db.query(User).filter(User.id == r.learner_id).first()
        if sender:
            result.append({
                "id": r.id,
                "learner_id": r.learner_id,
                "name": f"{sender.first_name} {sender.last_name}",
                "initials": f"{sender.first_name[0]}{sender.last_name[0]}".upper(),
                "subject": r.subject or "Study session",
                "match_type": r.match_type,
                "department": sender.department or "—",
                "year": sender.year or "—",
                "status": r.status,
                "createdAt": str(r.created_at) if hasattr(r, 'created_at') else ""
            })
    return {"requests": result}