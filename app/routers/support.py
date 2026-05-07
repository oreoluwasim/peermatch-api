from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.database import get_db
from app.models.user import User
from app.models.session import SupportConversation, SupportMessage
from app.services.support_ai import get_ai_support_response
from pydantic import BaseModel
from typing import Optional
import os

router = APIRouter(prefix="/support", tags=["support"])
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

class SendMessageRequest(BaseModel):
    message: str
    dispute_id: Optional[int] = None

class AdminReplyRequest(BaseModel):
    message: str

# User sends a message — creates conversation if none exists, gets AI response
@router.post("/message")
def send_support_message(
    body: SendMessageRequest,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    # Check if existing conversation is resolved
    existing = db.query(SupportConversation).filter(
        SupportConversation.user_id == user_id
    ).order_by(SupportConversation.created_at.desc()).first()

    if existing and existing.status == "resolved":
        # Start a fresh conversation instead
        existing = None

    if not existing:
        existing = SupportConversation(
            user_id=user_id,
            status="open",
            dispute_id=body.dispute_id
        )
        db.add(existing)
        db.commit()
        db.refresh(existing)

    conversation = existing

    # Save user message
    user_msg = SupportMessage(
        conversation_id=conversation.id,
        sender="user",
        content=body.message
    )
    db.add(user_msg)
    db.commit()

    # Get conversation history for context
    history = db.query(SupportMessage).filter(
        SupportMessage.conversation_id == conversation.id
    ).order_by(SupportMessage.created_at).all()
    history_list = [{"sender": m.sender, "content": m.content} for m in history]

    # Get AI response
    ai_result = get_ai_support_response(body.message, history_list[:-1])

    # Save AI response
    ai_msg = SupportMessage(
        conversation_id=conversation.id,
        sender="ai",
        content=ai_result["answer"]
    )
    db.add(ai_msg)

    if ai_result["escalate"] and conversation.status == "open":
        conversation.status = "escalated"

    db.commit()

    return {
        "conversationId": conversation.id,
        "answer": ai_result["answer"],
        "escalated": ai_result["escalate"],
        "status": conversation.status
    }

# User gets their conversation history
@router.get("/conversation")
def get_my_conversation(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    conversation = db.query(SupportConversation).filter(
        SupportConversation.user_id == user_id
    ).order_by(SupportConversation.created_at.desc()).first()

    if not conversation:
        return {"conversation": None, "messages": []}

    messages = db.query(SupportMessage).filter(
        SupportMessage.conversation_id == conversation.id
    ).order_by(SupportMessage.created_at).all()

    return {
        "conversation": {
            "id": conversation.id,
            "status": conversation.status
        },
        "messages": [
            {
                "id": m.id,
                "sender": m.sender,
                "content": m.content,
                "createdAt": m.created_at.strftime("%H:%M") if m.created_at else "—"
            }
            for m in messages
        ]
    }

# User closes/resolves their conversation
@router.put("/conversation/close")
def close_conversation(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db)
):
    conversation = db.query(SupportConversation).filter(
        SupportConversation.user_id == user_id,
        SupportConversation.status.in_(["open", "escalated"])
    ).first()
    if conversation:
        conversation.status = "resolved"
        db.commit()
    return {"message": "Conversation closed"}

# Admin gets all conversations
@router.get("/admin/conversations")
def get_all_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user)
):
    conversations = db.query(SupportConversation).order_by(
        SupportConversation.updated_at.desc()
    ).all()

    result = []
    for c in conversations:
        user = db.query(User).filter(User.id == c.user_id).first()
        last_msg = db.query(SupportMessage).filter(
            SupportMessage.conversation_id == c.id
        ).order_by(SupportMessage.created_at.desc()).first()
        result.append({
            "id": c.id,
            "userId": c.user_id,
            "userName": f"{user.first_name} {user.last_name}" if user else "Unknown",
            "userRole": user.role if user else "—",
            "status": c.status,
            "disputeId": c.dispute_id,
            "lastMessage": last_msg.content[:80] if last_msg else "No messages",
            "lastSender": last_msg.sender if last_msg else "—",
            "createdAt": c.created_at.strftime("%b %d, %Y") if c.created_at else "—"
        })
    return {"conversations": result}

# Admin gets messages in a specific conversation
@router.get("/admin/conversations/{conversation_id}")
def get_conversation_messages(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user)
):
    messages = db.query(SupportMessage).filter(
        SupportMessage.conversation_id == conversation_id
    ).order_by(SupportMessage.created_at).all()

    conversation = db.query(SupportConversation).filter(
        SupportConversation.id == conversation_id
    ).first()

    user = db.query(User).filter(User.id == conversation.user_id).first()

    return {
        "conversation": {
            "id": conversation.id,
            "status": conversation.status,
            "userName": f"{user.first_name} {user.last_name}" if user else "Unknown",
            "userRole": user.role if user else "—"
        },
        "messages": [
            {
                "id": m.id,
                "sender": m.sender,
                "content": m.content,
                "createdAt": m.created_at.strftime("%H:%M, %b %d") if m.created_at else "—"
            }
            for m in messages
        ]
    }

# Admin replies to a conversation
@router.post("/admin/conversations/{conversation_id}/reply")
def admin_reply(
    conversation_id: int,
    body: AdminReplyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user)
):
    conversation = db.query(SupportConversation).filter(
        SupportConversation.id == conversation_id
    ).first()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    msg = SupportMessage(
        conversation_id=conversation_id,
        sender="admin",
        content=body.message
    )
    db.add(msg)
    db.commit()
    return {"message": "Reply sent"}

# Admin resolves a conversation
@router.put("/admin/conversations/{conversation_id}/resolve")
def admin_resolve_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user)
):
    conversation = db.query(SupportConversation).filter(
        SupportConversation.id == conversation_id
    ).first()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conversation.status = "resolved"

    # Add automated closing message visible to the user
    closing_msg = SupportMessage(
        conversation_id=conversation_id,
        sender="ai",
        content="Your support conversation has been marked as resolved by the admin team. I hope your issue was addressed! If you have any other questions or need further help, feel free to start a new conversation."
    )
    db.add(closing_msg)
    db.commit()
    return {"message": "Conversation resolved"}