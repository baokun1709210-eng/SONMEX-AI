import os
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from sqlalchemy import select
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from .database import get_db
from .models import User
from .schemas import RegisterIn, LoginIn, GoogleIn, UserOut
from .security import hash_password, verify_password, create_token, current_user

router = APIRouter(prefix="/api/auth", tags=["authentication"])

def set_session(response: Response, user: User):
    response.set_cookie(
        "sonmex_session", create_token(user), httponly=True,
        secure=os.getenv("COOKIE_SECURE", "true").lower() == "true",
        samesite=os.getenv("COOKIE_SAMESITE", "lax"),
        max_age=7 * 24 * 60 * 60, path="/")

@router.post("/register", response_model=UserOut)
def register(data: RegisterIn, response: Response, db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "This email is already registered.")
    user = User(email=email, name=data.name.strip(), password_hash=hash_password(data.password))
    db.add(user); db.commit(); db.refresh(user)
    set_session(response, user)
    return user

@router.post("/login", response_model=UserOut)
def login(data: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if not user or not user.password_hash or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Incorrect email or password.")
    if not user.is_active:
        raise HTTPException(403, "This account has been disabled.")
    set_session(response, user)
    return user

@router.post("/google", response_model=UserOut)
def google_login(data: GoogleIn, response: Response, db: Session = Depends(get_db)):
    client_id = os.getenv("GOOGLE_CLIENT_ID", "")
    if not client_id:
        raise HTTPException(503, "Google sign-in is not configured.")
    try:
        info = id_token.verify_oauth2_token(data.credential, google_requests.Request(), client_id)
        email = info.get("email", "").lower()
        if not email or not info.get("email_verified"):
            raise ValueError("Google email is not verified.")
        sub = info["sub"]
    except Exception:
        raise HTTPException(401, "Google credential could not be verified.")
    user = db.scalar(select(User).where(User.google_sub == sub))
    if not user:
        user = db.scalar(select(User).where(User.email == email))
        if user:
            user.google_sub = sub
        else:
            user = User(email=email, name=info.get("name", "SONMEX User"), google_sub=sub)
            db.add(user)
        db.commit(); db.refresh(user)
    if not user.is_active:
        raise HTTPException(403, "This account has been disabled.")
    set_session(response, user)
    return user

@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user

@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("sonmex_session", path="/")
    return {"ok": True}
