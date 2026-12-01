"""Login: email (@gmail.com only) + password.

Signing in creates a random session token. The browser sends it as `Authorization: Bearer <token>`.
Behind proxies that drop that header (the Snowsight preview), SESSION_IN_URL=1 lets the site send it as the
`?session=` URL parameter instead. Only a SHA-256 hash of each token is stored, and passwords are stored as
salted PBKDF2 hashes, never as plain text.
"""
import hashlib
import hmac
import re
import secrets
from datetime import timedelta

from fastapi import Depends, HTTPException, Query, Request
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session as DBSession

from . import config
from .database import get_db
from .models import AuthSession, User, utcnow

# Gmail user names: letters, numbers and dots (a "+tag" is also delivered), then @gmail.com and nothing else.
EMAIL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9.+]{0,62}[a-z0-9])?@gmail\.com$")
_PBKDF2_ROUNDS = 200_000


def normalise_email(email: str | None) -> str:
    return (email or "").strip().lower()


def is_valid_email(email: str) -> bool:
    return bool(EMAIL_RE.fullmatch(email)) and ".." not in email


def password_problem(password: str) -> str | None:
    if len(password) < config.PASSWORD_MIN_LENGTH:
        return f"Use at least {config.PASSWORD_MIN_LENGTH} characters."
    if len(password) > 128:
        return "Use at most 128 characters."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"[0-9]", password):
        return "Use at least one letter and one number."
    return None


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _PBKDF2_ROUNDS)
    return f"pbkdf2_sha256${_PBKDF2_ROUNDS}${salt.hex()}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    try:
        algo, rounds, salt, digest = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        test = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds))
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(test.hex(), digest)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(db: DBSession, user: User) -> str:
    token = secrets.token_urlsafe(32)
    now = utcnow()
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= now))  # tidy up old sessions
    db.add(AuthSession(user_id=user.id, token_hash=_token_hash(token), expires_at=now + timedelta(days=config.SESSION_DAYS)))
    db.commit()
    return token


def end_session(db: DBSession, token: str | None):
    if token:
        db.execute(delete(AuthSession).where(AuthSession.token_hash == _token_hash(token)))
        db.commit()


def find_user(db: DBSession, name: str | None) -> User | None:
    """By public user name (case-insensitive)."""
    if not name or not name.strip():
        return None
    return db.scalar(select(User).where(func.lower(User.name) == name.strip().lower()))


def find_by_email(db: DBSession, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == normalise_email(email)))


def request_token(request: Request, session: str | None = Query(None, include_in_schema=False)) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip() or None
    return session or None


def get_optional_user(token: str | None = Depends(request_token), db: DBSession = Depends(get_db)) -> User | None:
    if not token:
        return None
    row = db.scalar(select(AuthSession).where(AuthSession.token_hash == _token_hash(token)))
    if not row or row.expires_at <= utcnow():
        return None
    user = db.get(User, row.user_id)
    return None if user is None or user.is_banned else user  # a banned account acts as signed out


def get_current_user(acting: User | None = Depends(get_optional_user)) -> User:
    if acting is None:
        raise HTTPException(status_code=401, detail={"message": "Please sign in first.", "code": "login_required"})
    return acting


def get_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Only admins can open this page.")
    return user
