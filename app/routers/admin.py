from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from typing import List
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.database import get_db
from app.models.user import User, TutorVerification
from app.models.session import MatchRequest, Session as SessionModel, Dispute
import shutil, uuid, os

router = APIRouter(prefix="/admin", tags=["admin"])
bearer = HTTPBearer()
SECRET_KEY = os.getenv("SECRET_KEY", "secret")
ALGORITHM = os.getenv("ALGORITHM", "HS256")

def get_admin_user(
    creds: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db)
):
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload.get("sub"))
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        return user
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

@router.post("/verifications")
async def submit_verification(
    subjects: str = Form(...),
    declaration: str = Form(...),
    file: UploadFile = File(...),
    file2: UploadFile = File(None),
    creds: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db)
):
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload.get("sub"))
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    existing = db.query(TutorVerification).filter(
        TutorVerification.user_id == user_id,
        TutorVerification.status == "pending"
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="You already have a pending verification")

    uploads_dir = "uploads"
    os.makedirs(uploads_dir, exist_ok=True)

    # Save primary file (transcript)
    ext1 = file.filename.split(".")[-1]
    filename1 = f"{uuid.uuid4()}.{ext1}"
    filepath1 = os.path.join(uploads_dir, filename1)
    with open(filepath1, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Save optional second file (recommendation letter)
    filepath2 = None
    if file2 and file2.filename:
        ext2 = file2.filename.split(".")[-1]
        filename2 = f"{uuid.uuid4()}.{ext2}"
        filepath2 = os.path.join(uploads_dir, filename2)
        with open(filepath2, "wb") as buffer:
            shutil.copyfileobj(file2.file, buffer)

    verification = TutorVerification(
        user_id=user_id,
        subjects=subjects,
        declaration=declaration,
        credential_file=filepath1,
        credential_file_2=filepath2,
        status="pending"
    )
    db.add(verification)
    db.commit()
    db.refresh(verification)

    return {"message": "Verification submitted successfully", "id": verification.id}

@router.get("/dashboard")
def admin_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user)
):
    total_users = db.query(User).count()
    pending_verifications = db.query(TutorVerification).filter(
        TutorVerification.status == "pending"
    ).count()
    total_sessions = db.query(SessionModel).count()
    total_matches = db.query(MatchRequest).count()
    active_tutors = db.query(User).filter(
        User.role == "tutor",
        User.is_verified_tutor == True
    ).count()
    recent_users = db.query(User).order_by(User.created_at.desc()).limit(5).all()

    return {
        "stats": {
            "totalUsers": total_users,
            "pendingVerifications": pending_verifications,
            "openDisputes": db.query(Dispute).filter(Dispute.status == "open").count(),
            "systemUptime": "99.4%",
            "totalSessions": total_sessions,
            "totalMatches": total_matches,
            "activeTutors": active_tutors
        },
        "recentUsers": [
            {
                "id": u.id,
                "name": f"{u.first_name} {u.last_name}",
                "role": u.role,
                "dept": u.department,
                "createdAt": str(u.created_at)
            } for u in recent_users
        ]
    }

@router.get("/users")
def get_all_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user)
):
    users = db.query(User).all()
    return {"users": [
        {
            "id": u.id,
            "name": f"{u.first_name} {u.last_name}",
            "studentId": u.student_id,
            "email": u.email,
            "role": u.role,
            "department": u.department,
            "year": u.year,
            "isActive": u.is_active,
            "isVerifiedTutor": u.is_verified_tutor
        } for u in users
    ]}

@router.put("/users/{user_id}/suspend")
def suspend_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot suspend yourself")
    user.is_active = not user.is_active
    db.commit()
    return {"message": "User status updated", "isActive": user.is_active}

@router.get("/verifications")
def get_pending_verifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user)
):
    pending = db.query(TutorVerification).filter(
        TutorVerification.status == "pending"
    ).all()
    result = []
    for v in pending:
        user = db.query(User).filter(User.id == v.user_id).first()
        result.append({
            "id": v.id,
            "user_id": v.user_id,
            "name": f"{user.first_name} {user.last_name}" if user else "Unknown",
            "subjects": v.subjects,
            "declaration": v.declaration or "",
            "credential_file": v.credential_file or "",
            "credential_file_2": v.credential_file_2 or "",
            "status": v.status,
            "submittedAt": str(v.submitted_at)
})

    # Also return all currently verified tutors for the revoke panel
    verified_tutors = db.query(User).filter(
        User.role == "tutor",
        User.is_verified_tutor == True
    ).all()
    verified = [
        {
            "id": u.id,
            "name": f"{u.first_name} {u.last_name}",
            "department": u.department or "—",
            "email": u.email
        }
        for u in verified_tutors
    ]

    return {"verifications": result, "verifiedTutors": verified}

@router.put("/verifications/{verification_id}/approve")
def approve_tutor(
    verification_id: int,
    action: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user)
):
    verification = db.query(TutorVerification).filter(
        TutorVerification.id == verification_id
    ).first()
    if not verification:
        raise HTTPException(status_code=404, detail="Verification not found")
    verification.status = "approved" if action == "approve" else "rejected"
    if action == "approve":
        user = db.query(User).filter(User.id == verification.user_id).first()
        if user:
            user.is_verified_tutor = True
    db.commit()
    return {"message": f"Tutor {verification.status}"}

@router.put("/users/{user_id}/revoke-verification")
def revoke_verification(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_verified_tutor = False
    # Also reset any approved verification records so they can resubmit
    db.query(TutorVerification).filter(
        TutorVerification.user_id == user_id,
        TutorVerification.status == "approved"
    ).update({"status": "revoked"})
    db.commit()
    return {"message": "Verification revoked", "userId": user_id}

@router.get("/stats")
def get_system_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user)
):
    return {
        "totalUsers": db.query(User).count(),
        "totalLearners": db.query(User).filter(User.role == "learner").count(),
        "totalTutors": db.query(User).filter(User.role == "tutor").count(),
        "verifiedTutors": db.query(User).filter(User.is_verified_tutor == True).count(),
        "totalSessions": db.query(SessionModel).count(),
        "completedSessions": db.query(SessionModel).filter(SessionModel.status == "completed").count(),
        "totalMatches": db.query(MatchRequest).count(),
        "acceptedMatches": db.query(MatchRequest).filter(MatchRequest.status == "accepted").count(),
    }