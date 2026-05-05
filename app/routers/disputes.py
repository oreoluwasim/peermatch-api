from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.database import get_db
from app.models.user import User
from app.models.session import Dispute
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import os

router = APIRouter(prefix="/disputes", tags=["disputes"])
bearer = HTTPBearer()
SECRET_KEY = os.getenv("SECRET_KEY", "secret")
ALGORITHM = os.getenv("ALGORITHM", "HS256")

def get_current_user_id(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        return int(payload.get("sub"))
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

def get_admin_user(
    creds: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db)
):
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload.get("sub"))
        user = db.query(User).filter(User.id == user_id).first()
        if not user or user.role != "admin":
            raise HTTPException(status_code=403, detail="Admin access required")
        return user
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

class FileDisputeRequest(BaseModel):
    against_user_id: int        # tutor_id if learner filing, learner_id if tutor filing
    dispute_type: str
    description: str
    session_id: Optional[int] = None

class ResolveDisputeRequest(BaseModel):
    resolution_note: Optional[str] = ""

# Learner files a dispute
@router.post("/file")
def file_dispute(
    body: FileDisputeRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    against = db.query(User).filter(User.id == body.against_user_id).first()
    if not against:
        raise HTTPException(status_code=404, detail="User not found")

    # Determine learner_id and tutor_id based on who is filing
    if user.role == "learner":
        learner_id = user_id
        tutor_id = body.against_user_id
    else:
        learner_id = body.against_user_id
        tutor_id = user_id

    dispute = Dispute(
        filed_by=user_id,
        learner_id=learner_id,
        tutor_id=tutor_id,
        dispute_type=body.dispute_type,
        description=body.description,
        status="open"
    )
    db.add(dispute)
    db.commit()
    db.refresh(dispute)
    return {"message": "Dispute filed successfully", "id": dispute.id}

# Admin gets all disputes
@router.get("/all")
def get_all_disputes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user)
):
    disputes = db.query(Dispute).order_by(Dispute.created_at.desc()).all()
    result = []
    for d in disputes:
        learner = db.query(User).filter(User.id == d.learner_id).first()
        tutor = db.query(User).filter(User.id == d.tutor_id).first()
        result.append({
            "id": d.id,
            "type": d.dispute_type,
            "learner": f"{learner.first_name} {learner.last_name}" if learner else "Unknown",
            "tutor": f"{tutor.first_name} {tutor.last_name}" if tutor else "Unknown",
            "description": d.description,
            "status": d.status,
            "resolutionNote": d.resolution_note or "",
            "filedAt": d.created_at.strftime("%b %d, %Y") if d.created_at else "—",
            "resolvedAt": d.resolved_at.strftime("%b %d, %Y") if d.resolved_at else None
        })
    return {"disputes": result}

# Admin resolves a dispute
@router.put("/{dispute_id}/resolve")
def resolve_dispute(
    dispute_id: int,
    body: ResolveDisputeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user)
):
    dispute = db.query(Dispute).filter(Dispute.id == dispute_id).first()
    if not dispute:
        raise HTTPException(status_code=404, detail="Dispute not found")
    if dispute.status == "resolved":
        raise HTTPException(status_code=400, detail="Dispute already resolved")
    dispute.status = "resolved"
    dispute.resolution_note = body.resolution_note
    dispute.resolved_at = datetime.utcnow()
    db.commit()
    return {"message": "Dispute resolved"}

# Learner gets their own disputes
@router.get("/mine")
def get_my_disputes(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Return disputes filed by this user regardless of role
    disputes = db.query(Dispute).filter(
        Dispute.filed_by == user_id
    ).order_by(Dispute.created_at.desc()).all()

    result = []
    for d in disputes:
        learner = db.query(User).filter(User.id == d.learner_id).first()
        tutor = db.query(User).filter(User.id == d.tutor_id).first()
        other = tutor if user.role == "learner" else learner
        result.append({
            "id": d.id,
            "type": d.dispute_type,
            "against": f"{other.first_name} {other.last_name}" if other else "Unknown",
            "description": d.description,
            "status": d.status,
            "filedAt": d.created_at.strftime("%b %d, %Y") if d.created_at else "—"
        })
    return {"disputes": result}