from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.database import get_db
from app.models.user import User
from app.models.session import Payment, Session as SessionModel
from pydantic import BaseModel
import os, httpx

router = APIRouter(prefix="/payments", tags=["payments"])
bearer = HTTPBearer()
SECRET_KEY = os.getenv("SECRET_KEY", "secret")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
PAYSTACK_SECRET = os.getenv("PAYSTACK_SECRET_KEY", "")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")  # add this
print(f"FRONTEND_URL loaded: {FRONTEND_URL}")  # add this
def get_current_user_id(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        return int(payload.get("sub"))
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

class InitializePaymentRequest(BaseModel):
    session_id: int
    amount: float  # in Naira

@router.post("/initialize")
async def initialize_payment(
    body: InitializePaymentRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    session = db.query(SessionModel).filter(SessionModel.id == body.session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Convert Naira to kobo (Paystack uses kobo)
    amount_kobo = int(body.amount * 100)

    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://api.paystack.co/transaction/initialize",
            headers={
                "Authorization": f"Bearer {PAYSTACK_SECRET}",
                "Content-Type": "application/json"
            },
            json={
                "email": user.email,
                "amount": amount_kobo,
                "currency": "NGN",
                "metadata": {
                    "session_id": body.session_id,
                    "learner_id": user_id,
                    "tutor_id": session.tutor_id
                },
                "callback_url": f"{FRONTEND_URL}/payment/verify"
            }
        )

    if response.status_code != 200:
        raise HTTPException(status_code=400, detail="Payment initialization failed")

    data = response.json()
    return {
        "authorization_url": data["data"]["authorization_url"],
        "reference": data["data"]["reference"],
        "access_code": data["data"]["access_code"]
    }

@router.get("/verify/{reference}")
async def verify_payment(
    reference: str,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"https://api.paystack.co/transaction/verify/{reference}",
            headers={"Authorization": f"Bearer {PAYSTACK_SECRET}"}
        )

    if response.status_code != 200:
        raise HTTPException(status_code=400, detail="Verification failed")

    data = response.json()["data"]

    if data["status"] != "success":
        return {"status": "failed", "message": "Payment was not successful"}

    # Extract metadata
    metadata = data.get("metadata", {})
    session_id = metadata.get("session_id")
    tutor_id = metadata.get("tutor_id")
    amount_naira = data["amount"] / 100

    # Save payment record
    existing = db.query(Payment).filter(Payment.session_id == session_id).first()
    if not existing:
        payment = Payment(
            session_id=session_id,
            tutor_id=tutor_id,
            learner_id=user_id,
            amount=amount_naira,
            status="paid"
        )
        db.add(payment)
        db.commit()

    return {
        "status": "success",
        "amount": amount_naira,
        "reference": reference,
        "session_id": session_id
    }