import os, base64, re
import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from .database import get_db
from .models import User, Conversation, Message, utcnow
from .schemas import ChatIn
from .security import current_user

router = APIRouter(prefix="/api", tags=["AI"])

def validate_image(data_url: str | None):
    if not data_url:
        return
    max_bytes = int(os.getenv("MAX_IMAGE_BYTES", "8388608"))
    match = re.fullmatch(r"data:(image/(?:png|jpeg|webp|gif));base64,([A-Za-z0-9+/=]+)", data_url)
    if not match:
        raise HTTPException(400, "Unsupported image. Use PNG, JPEG, WEBP or GIF.")
    try:
        raw = base64.b64decode(match.group(2), validate=True)
    except Exception:
        raise HTTPException(400, "Invalid image data.")
    if len(raw) > max_bytes:
        raise HTTPException(413, "Image exceeds the upload limit.")

def daily_usage(db: Session, user: User) -> int:
    from datetime import datetime, timezone
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return db.scalar(select(func.count(Message.id))
        .join(Conversation, Message.conversation_id == Conversation.id)
        .where(Conversation.user_id == user.id, Message.role == "user", Message.created_at >= start)) or 0

@router.get("/conversations")
def list_conversations(db: Session = Depends(get_db), user: User = Depends(current_user)):
    rows = db.scalars(select(Conversation).where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc()).limit(100)).all()
    return [{"id": c.id, "title": c.title, "updated_at": c.updated_at.isoformat()} for c in rows]

@router.post("/conversations")
def create_conversation(db: Session = Depends(get_db), user: User = Depends(current_user)):
    c = Conversation(user_id=user.id, title="New conversation")
    db.add(c); db.commit(); db.refresh(c)
    return {"id": c.id, "title": c.title}

@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    c = db.scalar(select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user.id))
    if not c:
        raise HTTPException(404, "Conversation not found.")
    return {"id": c.id, "title": c.title, "messages": [
        {"role": m.role, "content": m.content, "image_data_url": m.image_data} for m in c.messages]}

@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    c = db.scalar(select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user.id))
    if not c:
        raise HTTPException(404, "Conversation not found.")
    db.delete(c); db.commit()
    return {"ok": True}

@router.post("/conversations/{conversation_id}/messages")
async def send_message(conversation_id: int, data: ChatIn,
                       db: Session = Depends(get_db), user: User = Depends(current_user)):
    if not data.message.strip() and not data.image_data_url:
        raise HTTPException(400, "Enter a message or attach an image.")
    validate_image(data.image_data_url)
    limit = int(os.getenv("DAILY_MESSAGE_LIMIT", "50"))
    used = daily_usage(db, user)
    if used >= limit:
        raise HTTPException(429, f"Daily free limit reached ({limit} messages). Try again tomorrow.")
    conversation = db.scalar(select(Conversation).where(
        Conversation.id == conversation_id, Conversation.user_id == user.id))
    if not conversation:
        raise HTTPException(404, "Conversation not found.")
    api_key = os.getenv("TOKENROUTER_API_KEY", "")
    if not api_key:
        raise HTTPException(503, "AI service is not configured. Contact the administrator.")
    user_text = data.message.strip() or "Please analyze this image."
    db.add(Message(conversation_id=conversation.id, role="user", content=user_text, image_data=data.image_data_url))
    if conversation.title == "New conversation":
        conversation.title = user_text[:70]
    conversation.updated_at = utcnow()
    db.commit()
    history = db.scalars(select(Message).where(Message.conversation_id == conversation.id)
        .order_by(Message.created_at.desc()).limit(21)).all()
    history = list(reversed(history))
    messages = [{"role": "system", "content":
        "You are SONMEX AI, a helpful public AI assistant. Respond in the user's language. Be accurate, clear and respectful."}]
    for m in history:
        content = ([{"type": "text", "text": m.content},
                    {"type": "image_url", "image_url": {"url": m.image_data}}]
                   if m.image_data else m.content)
        messages.append({"role": m.role, "content": content})
    base = os.getenv("TOKENROUTER_BASE_URL", "https://api.tokenrouter.com/v1").rstrip("/")
    model = os.getenv("TOKENROUTER_MODEL", "deepseek/deepseek-v4.1-flash-1017-free")
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(90.0, connect=15.0)) as client:
            response = await client.post(base + "/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": model, "messages": messages, "temperature": 0.7, "stream": False})
        if response.status_code >= 400:
            detail = "AI provider returned an error."
            try: detail = response.json().get("error", {}).get("message", detail)
            except Exception: pass
            raise HTTPException(502, detail[:500])
        answer = response.json()["choices"][0]["message"]["content"]
        if not isinstance(answer, str): answer = str(answer)
    except HTTPException:
        raise
    except httpx.TimeoutException:
        raise HTTPException(504, "AI request timed out. Please try again.")
    except Exception:
        raise HTTPException(502, "Could not reach the AI provider.")
    db.add(Message(conversation_id=conversation.id, role="assistant", content=answer))
    conversation.updated_at = utcnow()
    db.commit()
    return {"reply": answer, "used_today": used + 1, "daily_limit": limit}
