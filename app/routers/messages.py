from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.database import get_db
from app.models.user import User
from app.models.session import Message, MatchRequest
from pydantic import BaseModel
import os

router = APIRouter(prefix="/messages", tags=["messages"])
bearer = HTTPBearer()
SECRET_KEY = os.getenv("SECRET_KEY", "secret")
ALGORITHM = os.getenv("ALGORITHM", "HS256")

def get_current_user_id(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        return int(payload.get("sub"))
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

class SendMessageRequest(BaseModel):
    receiver_id: int
    content: str

@router.get("/contacts")
def get_contacts(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    # Find all users this person has exchanged messages with
    sent = db.query(Message).filter(Message.sender_id == user_id).all()
    received = db.query(Message).filter(Message.receiver_id == user_id).all()

    contact_ids = set()
    for m in sent:
        contact_ids.add(m.receiver_id)
    for m in received:
        contact_ids.add(m.sender_id)

    contacts = []
    for cid in contact_ids:
        contact = db.query(User).filter(User.id == cid).first()
        if not contact:
            continue

        # Get last message between the two users
        last_msg = db.query(Message).filter(
            ((Message.sender_id == user_id) & (Message.receiver_id == cid)) |
            ((Message.sender_id == cid) & (Message.receiver_id == user_id))
        ).order_by(Message.created_at.desc()).first()

        # Count unread (received but not from me)
        unread = db.query(Message).filter(
            Message.sender_id == cid,
            Message.receiver_id == user_id
        ).count()

        contacts.append({
            "id": cid,
            "name": f"{contact.first_name} {contact.last_name}",
            "initials": f"{contact.first_name[0]}{contact.last_name[0]}".upper(),
            "role": contact.role,
            "lastMessage": last_msg.content if last_msg else "",
            "lastTime": str(last_msg.created_at) if last_msg else "",
            "unread": unread
        })

    return {"contacts": contacts}

@router.get("/{other_user_id}")
def get_conversation(
    other_user_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    messages = db.query(Message).filter(
        ((Message.sender_id == user_id) & (Message.receiver_id == other_user_id)) |
        ((Message.sender_id == other_user_id) & (Message.receiver_id == user_id))
    ).order_by(Message.created_at.asc()).all()

    return {"messages": [
        {
            "id": m.id,
            "from": "me" if m.sender_id == user_id else "them",
            "text": m.content,
            "time": str(m.created_at)
        } for m in messages
    ]}

@router.post("/send")
def send_message(
    body: SendMessageRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    receiver = db.query(User).filter(User.id == body.receiver_id).first()
    if not receiver:
        raise HTTPException(status_code=404, detail="Receiver not found")

    # Check they have an accepted match in either direction
    match = db.query(MatchRequest).filter(
        MatchRequest.status == "accepted",
    ).filter(
        ((MatchRequest.learner_id == user_id) & (MatchRequest.tutor_id == body.receiver_id)) |
        ((MatchRequest.learner_id == body.receiver_id) & (MatchRequest.tutor_id == user_id))
    ).first()

    if not match:
        raise HTTPException(status_code=403, detail="You can only message matched peers")

    message = Message(
        sender_id=user_id,
        receiver_id=body.receiver_id,
        content=body.content
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return {
        "id": message.id,
        "from": "me",
        "text": message.content,
        "time": str(message.created_at)
    }