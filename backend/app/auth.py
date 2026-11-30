"""Who is acting? There is no login. People are identified only by their user name: the name they
typed the first time they sold a crop or placed a bid. Names are unique (case-insensitive).

The site sends the name as the `user` query parameter on every request (e.g. `?user=Ramesh%20Gowda`).
A plain URL parameter is used instead of a header or cookie so it also works behind proxies such as
the Snowsight preview, which drop custom headers.

Not secure on purpose for this prototype: anyone who sends a name acts as that user.
"""
from fastapi import Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DBSession

from .database import get_db
from .models import User


def find_user(db: DBSession, name: str | None) -> User | None:
    if not name or not name.strip():
        return None
    return db.scalar(select(User).where(func.lower(User.name) == name.strip().lower()))


def get_optional_user(user: str | None = Query(None, description="User name of the person acting"),
                      db: DBSession = Depends(get_db)) -> User | None:
    return find_user(db, user)


def get_current_user(acting: User | None = Depends(get_optional_user)) -> User:
    if acting is None:
        raise HTTPException(status_code=401, detail={"message": "Please enter your details first.", "code": "details_required"})
    return acting
