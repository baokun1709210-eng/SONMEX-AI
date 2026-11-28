import os
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from .database import Base, engine, SessionLocal
from .models import User
from .security import hash_password, validate_secret
from .auth import router as auth_router
from .ai import router as ai_router
from .admin import router as admin_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_secret()
    Base.metadata.create_all(bind=engine)
    admin_email = os.getenv("ADMIN_EMAIL", "").lower().strip()
    admin_password = os.getenv("ADMIN_PASSWORD", "")
    if admin_email and admin_password:
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == admin_email))
            if not user:
                db.add(User(email=admin_email, name="SONMEX Administrator",
                            password_hash=hash_password(admin_password), is_admin=True))
                db.commit()
            elif not user.is_admin:
                user.is_admin = True
                db.commit()
    yield

app = FastAPI(title="SONMEX AI API", version="1.0.0", lifespan=lifespan)
frontend = Path(__file__).resolve().parents[2] / "frontend"
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:8000")],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"]
)
app.include_router(auth_router)
app.include_router(ai_router)
app.include_router(admin_router)

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "SONMEX AI"}

if frontend.exists():
    app.mount("/", StaticFiles(directory=str(frontend), html=True), name="frontend")
