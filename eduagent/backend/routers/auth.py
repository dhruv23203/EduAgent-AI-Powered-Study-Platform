import re
import secrets
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token
from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agents import llm
from config import get_settings
from db.database import get_db
from db.models import User
from services import cache, mailer
from services.security import client_ip, current_user, end_session, hash_password, limit, start_session, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _email(value: str) -> str:
    value = value.strip().lower()
    if len(value) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s.]+", value):
        raise ValueError("Please enter a valid email address.")
    return value


Email = Annotated[str, AfterValidator(_email)]
Password = Annotated[str, Field(min_length=8, max_length=128)]


class Signup(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: Email
    password: Password


class Login(BaseModel):
    email: Email
    password: str = Field(max_length=128)


class Google(BaseModel):
    credential: str = Field(max_length=5000)


class Forgot(BaseModel):
    email: Email


class Reset(BaseModel):
    token: str = Field(max_length=100)
    password: Password


class DeleteAccount(BaseModel):
    confirm: str


def profile(user: User) -> dict:
    return {"id": user.id, "name": user.name, "email": user.email, "coins": user.coins, "ai": llm.usage(user.id)}


@router.get("/config")
def public_config() -> dict:
    settings = get_settings()
    return {"google_client_id": settings.google_client_id, "password_reset": mailer.enabled(), "support_email": settings.support_email, "max_request_mb": settings.max_request_mb}


@router.post("/signup", status_code=201)
def signup(payload: Signup, request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    limit(f"signup:{client_ip(request)}", 30, 3600)
    user = User(name=payload.name.strip() or "Student", email=payload.email, password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        raise HTTPException(status_code=409, detail="This email already has an account. Try signing in instead.") from exc
    start_session(response, user)
    return profile(user)


@router.post("/login")
def login(payload: Login, request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    limit(f"login:{payload.email}", 10, 900)
    limit(f"login-ip:{client_ip(request)}", 60, 900)
    user = db.scalar(select(User).where(User.email == payload.email))
    if not verify_password(payload.password, user.password_hash if user else None):
        raise HTTPException(status_code=401, detail="That email and password do not match.")
    cache.delete(f"rate:login:{payload.email}")
    start_session(response, user)
    return profile(user)


@router.post("/google")
def google_login(payload: Google, request: Request, response: Response, db: Session = Depends(get_db)) -> dict:
    limit(f"google:{client_ip(request)}", 60, 900)
    client_id = get_settings().google_client_id
    if not client_id:
        raise HTTPException(status_code=404, detail="Google sign-in is not available.")
    try:
        # Checks Google's signature, the audience, the issuer and the expiry.
        data = id_token.verify_oauth2_token(payload.credential, GoogleRequest(), client_id)
    except (ValueError, GoogleAuthError) as exc:
        raise HTTPException(status_code=401, detail="Google sign-in could not be verified. Please try again.") from exc
    if not data.get("email_verified"):
        raise HTTPException(status_code=401, detail="Please verify your email with Google first.")
    email = data["email"].lower()
    user = db.scalar(select(User).where(User.google_sub == data["sub"]))
    if user is None:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(name=(data.get("name") or email.split("@")[0])[:80], email=email)
            db.add(user)
        else:
            # Google proves who owns the address. Any password set earlier was never proven, so drop it.
            user.password_hash = None
            user.token_version += 1
        user.google_sub = data["sub"]
        db.commit()
    start_session(response, user)
    return profile(user)


@router.get("/me")
def me(user: User = Depends(current_user)) -> dict:
    return profile(user)


@router.post("/logout", status_code=204)
def logout(response: Response) -> None:
    end_session(response)


@router.post("/logout-everywhere", status_code=204)
def logout_everywhere(response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)) -> None:
    user.token_version += 1
    db.commit()
    end_session(response)


@router.post("/forgot", status_code=202)
def forgot(payload: Forgot, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db)) -> dict:
    if not mailer.enabled():
        raise HTTPException(status_code=404, detail="Password reset by email is not available.")
    limit(f"forgot:{payload.email}", 3, 3600)
    limit(f"forgot-ip:{client_ip(request)}", 20, 3600)
    user = db.scalar(select(User).where(User.email == payload.email))
    if user:
        token = secrets.token_urlsafe(32)
        cache.put(f"reset:{token}", user.id, 3600)
        link = f"{get_settings().app_url.rstrip('/')}/reset/?token={token}"
        tasks.add_task(
            mailer.send,
            user.email,
            "Reset your EduAgent password",
            f"Hi {user.name},\n\nUse this link within one hour to choose a new password:\n{link}\n\nIf you did not ask for this, you can ignore this email.",
        )
    return {"message": "If that email has an account, a reset link is on its way."}


@router.post("/reset")
def reset(payload: Reset, response: Response, db: Session = Depends(get_db)) -> dict:
    user = db.get(User, cache.pop(f"reset:{payload.token}") or "")
    if user is None:
        raise HTTPException(status_code=400, detail="This reset link has expired. Please ask for a new one.")
    user.password_hash = hash_password(payload.password)
    user.token_version += 1
    db.commit()
    start_session(response, user)
    return profile(user)


@router.delete("/me", status_code=204)
def delete_account(payload: DeleteAccount, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)) -> None:
    """Removes the learner and, through foreign keys, everything they own."""
    if payload.confirm.strip().lower() != user.email:
        raise HTTPException(status_code=400, detail="Type your account email to confirm.")
    db.delete(user)
    db.commit()
    end_session(response)
