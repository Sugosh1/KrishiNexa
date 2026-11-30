import html
import re
from datetime import datetime, timezone

PHONE_RE = re.compile(r"^[0-9]{10}$")
_TAG_RE = re.compile(r"<[^>]*>")
_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def is_valid_phone(phone: str) -> bool:
    """Exactly 10 characters, digits 0-9 only (no +91, spaces or symbols)."""
    return isinstance(phone, str) and bool(PHONE_RE.fullmatch(phone))


def clean_text(value: str | None, max_len: int = 200) -> str:
    """Strip HTML tags and control characters so stored text is safe to render anywhere.

    React escapes output too; this is defence in depth for any other consumer of the API.
    """
    if value is None:
        return ""
    value = html.unescape(str(value))
    value = _TAG_RE.sub("", value)
    value = _CTRL_RE.sub("", value)
    value = value.replace("<", "").replace(">", "")
    value = re.sub(r"\s+", " ", value).strip()
    return value[:max_len]


def iso(dt: datetime | None) -> str | None:
    """Serialize a naive-UTC datetime as ISO 8601 with an explicit Z."""
    if dt is None:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt.isoformat(timespec="seconds") + "Z"


def to_naive_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt  # assume already UTC
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def money(value: float) -> float:
    return round(float(value), 2)
