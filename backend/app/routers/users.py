from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession

from ..auth import find_user
from ..database import get_db
from ..models import User
from ..services.labels import label_for_user
from ..utils import clean_text, is_valid_phone, iso

router = APIRouter(prefix="/api/users", tags=["users"])


class NewUserIn(BaseModel):
    name: str
    phone: str
    location: str


def user_out(db: DBSession, user: User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "phone": user.phone,
        "location": user.location,
        "created_at": iso(user.created_at),
        "label": label_for_user(db, user.id),
    }


@router.post("", status_code=201)
def create_user(body: NewUserIn, db: DBSession = Depends(get_db)):
    """'Your details', asked before the first sale or bid. The name becomes the user name and must be new."""
    name, location = clean_text(body.name, 40), clean_text(body.location, 160)
    errors = {}
    if len(name) < 2:
        errors["name"] = "Please enter your name."
    elif find_user(db, name):
        errors["name"] = f'The name "{name}" is already taken. Please use a different name (for example, add your surname or village).'
    if not is_valid_phone(body.phone):
        errors["phone"] = "Enter a valid 10-digit phone number."
    if len(location) < 2:
        errors["location"] = "Please enter your location."
    if errors:
        status = 409 if list(errors) == ["name"] and "taken" in errors["name"] else 422
        raise HTTPException(status_code=status, detail={"message": next(iter(errors.values())), "fields": errors})
    user = User(name=name, phone=body.phone, location=location)
    db.add(user)
    db.commit()
    return user_out(db, user)


@router.get("/{name}")
def get_user(name: str, db: DBSession = Depends(get_db)):
    user = find_user(db, name)
    if not user:
        raise HTTPException(status_code=404, detail="No user with that name.")
    return user_out(db, user)
