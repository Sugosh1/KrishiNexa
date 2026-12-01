"""Accounts: sign up, sign in, sign out, and "who am I"."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession

from .. import config
from ..auth import (
    check_password, end_session, find_by_email, find_user, get_current_user, hash_password, is_valid_email,
    normalise_email, password_problem, request_token, start_session,
)
from ..database import get_db
from ..models import User
from ..ratelimit import RateLimiter
from ..services.labels import label_for_user
from ..services.spam import user_rates
from ..utils import clean_text, is_valid_phone, iso

router = APIRouter(prefix="/api/auth", tags=["login"])
login_limiter = RateLimiter(config.LOGIN_RATE_LIMIT_COUNT, config.LOGIN_RATE_LIMIT_SECONDS)


class SignUpIn(BaseModel):
    name: str = ""
    phone: str = ""
    location: str = ""
    email: str = ""
    password: str = ""


class LoginIn(BaseModel):
    email: str = ""
    password: str = ""


def user_out(db: DBSession, user: User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "phone": user.phone,
        "location": user.location,
        "email": user.email,
        "is_admin": user.is_admin,
        "created_at": iso(user.created_at),
        "label": label_for_user(db, user.id),
        "spam": user_rates(db, user.id),
        "wallet": round(user.wallet_paise / 100, 2),
    }


def _client(request: Request) -> str:
    return request.client.host if request.client else "?"


@router.post("/signup", status_code=201)
def sign_up(body: SignUpIn, request: Request, db: DBSession = Depends(get_db)):
    """Create an account. The name becomes the public user name and must be new; only @gmail.com emails."""
    if not login_limiter.allow(f"signup:{_client(request)}"):
        raise HTTPException(status_code=429, detail="Too many attempts. Please wait a few minutes.")
    name, location, email = clean_text(body.name, 40), clean_text(body.location, 160), normalise_email(body.email)
    errors = {}
    if len(name) < 2:
        errors["name"] = "Please enter your name."
    elif find_user(db, name):
        errors["name"] = f'The name "{name}" is already taken. Please use a different name (for example, add your surname or village).'
    if not is_valid_phone(body.phone):
        errors["phone"] = "Enter a valid 10-digit phone number."
    if len(location) < 2:
        errors["location"] = "Please enter your location."
    if not is_valid_email(email):
        errors["email"] = "Enter a Gmail address ending in @gmail.com."
    elif find_by_email(db, email):
        errors["email"] = "An account with this email already exists. Please sign in."
    if problem := password_problem(body.password):
        errors["password"] = problem
    if errors:
        raise HTTPException(status_code=422, detail={"message": next(iter(errors.values())), "fields": errors})
    user = User(name=name, phone=body.phone, location=location, email=email, password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    return {"token": start_session(db, user), "user": user_out(db, user)}


@router.post("/login")
def log_in(body: LoginIn, request: Request, db: DBSession = Depends(get_db)):
    email = normalise_email(body.email)
    if not login_limiter.allow(f"login:{_client(request)}:{email}"):
        raise HTTPException(status_code=429, detail="Too many sign-in attempts. Please wait a few minutes and try again.")
    if not is_valid_email(email):
        raise HTTPException(status_code=422, detail={"message": "Enter a Gmail address ending in @gmail.com.",
                                                     "fields": {"email": "Enter a Gmail address ending in @gmail.com."}})
    user = find_by_email(db, email)
    if not user or not check_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail={"message": "Wrong email or password.", "code": "bad_login"})
    if user.is_banned:  # only after the password check, so a ban does not reveal that the email exists
        raise HTTPException(status_code=403, detail={
            "message": f"This account has been banned by an admin. Reason: {user.ban_reason}", "code": "banned"})
    return {"token": start_session(db, user), "user": user_out(db, user)}


@router.post("/logout")
def log_out(token: str | None = Depends(request_token), db: DBSession = Depends(get_db)):
    end_session(db, token)
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    return user_out(db, user)
