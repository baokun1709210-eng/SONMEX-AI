from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from .database import get_db
from .models import User, Conversation, Message
from .security import admin_user

router = APIRouter(prefix="/api/admin", tags=["admin"])

@router.get("/stats")
def stats(db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    return {
        "users": db.scalar(select(func.count(User.id))) or 0,
        "active_users": db.scalar(select(func.count(User.id)).where(User.is_active == True)) or 0,
        "conversations": db.scalar(select(func.count(Conversation.id))) or 0,
        "messages": db.scalar(select(func.count(Message.id))) or 0
    }

@router.get("/users")
def users(db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    rows = db.scalars(select(User).order_by(User.created_at.desc()).limit(500)).all()
    return [{"id": u.id, "email": u.email, "name": u.name, "is_admin": u.is_admin,
             "is_active": u.is_active, "created_at": u.created_at.isoformat()} for u in rows]

@router.patch("/users/{user_id}")
def update_user(user_id: int, data: dict, db: Session = Depends(get_db),
                admin: User = Depends(admin_user)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found.")
    if user.id == admin.id and data.get("is_active") is False:
        raise HTTPException(400, "You cannot disable your own account.")
    if "is_active" in data:
        user.is_active = bool(data["is_active"])
    if "is_admin" in data:
        user.is_admin = bool(data["is_admin"])
    db.commit()
    return {"ok": True}
