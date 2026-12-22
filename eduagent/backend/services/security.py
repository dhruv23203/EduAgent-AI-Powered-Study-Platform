import base64
import hashlib
import hmac
import json
import os
import time

from fastapi import Cookie, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from config import get_settings
from db.database import get_db
from db.models import User
from services import cache

COOKIE = "ea_session"
ROUNDS = 600_000


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ROUNDS)
    return f"pbkdf2${ROUNDS}${salt.hex()}${digest.hex()}"


# Checked when an account does not exist, so response time does not reveal which emails are registered.
_DUMMY_HASH = hash_password("not-a-real-password")


def verify_password(password: str, stored: str | None) -> bool:
    _, rounds, salt, digest = (stored or _DUMMY_HASH).split("$")
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds)).hex()
    return hmac.compare_digest(check, digest) and stored is not None


def _sign(body: str) -> str:
    return hmac.new(get_settings().auth_secret.encode(), body.encode(), hashlib.sha256).hexdigest()


def create_token(user: User) -> str:
    expires = int(time.time()) + get_settings().session_days * 86400
    body = base64.urlsafe_b64encode(json.dumps({"sub": user.id, "ver": user.token_version, "exp": expires}).encode()).decode()
    return f"{body}.{_sign(body)}"


def read_token(token: str) -> dict | None:
    body, _, signature = token.partition(".")
    if not hmac.compare_digest(_sign(body).encode(), signature.encode()):
        return None
    payload = json.loads(base64.urlsafe_b64decode(body))
    return payload if payload["exp"] > time.time() else None


def start_session(response: Response, user: User) -> None:
    response.set_cookie(
        COOKIE,
        create_token(user),
        max_age=get_settings().session_days * 86400,
        httponly=True,
        secure=get_settings().is_production,
        samesite="lax",
        path="/",
    )


def end_session(response: Response) -> None:
    response.delete_cookie(COOKIE, path="/")


def current_user(ea_session: str = Cookie(default=""), db: Session = Depends(get_db)) -> User:
    payload = read_token(ea_session) if ea_session else None
    user = db.get(User, payload["sub"]) if payload else None
    if user is None or user.token_version != payload["ver"]:
        raise HTTPException(status_code=401, detail="Please sign in to continue.")
    return user


def limit(key: str, maximum: int, seconds: int) -> None:
    if cache.count(f"rate:{key}", seconds) > maximum:
        raise HTTPException(status_code=429, detail="Too many attempts. Please wait a few minutes and try again.")


def client_ip(request: Request) -> str:
    """The learner's address for rate limits. X-Forwarded-For is ignored because visitors can write their own."""
    header = get_settings().client_ip_header
    direct = request.client.host if request.client else "unknown"
    return (request.headers.get(header) if header else None) or direct
