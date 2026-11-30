"""Image storage behind a tiny interface so cloud storage (S3, GCS, Snowflake stage...) can be plugged in later."""
import io
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from . import config


class LocalStorage:
    """Saves files under UPLOAD_DIR and serves them from /uploads/<name>."""

    def __init__(self, root: Path, url_prefix: str = "/uploads"):
        self.root = root
        self.url_prefix = url_prefix
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, data: bytes, ext: str, folder: str = "") -> str:
        name = f"{uuid.uuid4().hex}.{ext}"  # always renamed; the original filename is never used
        target_dir = self.root / folder if folder else self.root
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / name).write_bytes(data)
        return f"{self.url_prefix}/{folder + '/' if folder else ''}{name}"


_storage = LocalStorage(config.UPLOAD_DIR)


def get_storage() -> LocalStorage:
    return _storage


async def read_validated_image(upload: UploadFile) -> tuple[bytes, str]:
    """Check size and real file type (by content, not by name). Returns (bytes, extension)."""
    max_bytes = config.MAX_UPLOAD_MB * 1024 * 1024
    data = await upload.read(max_bytes + 1)
    if not data:
        raise HTTPException(status_code=400, detail="Please choose a photo.")
    if len(data) > max_bytes:
        raise HTTPException(status_code=400, detail=f"Photo must be {config.MAX_UPLOAD_MB} MB or smaller.")
    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = (img.format or "").lower()
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise HTTPException(status_code=400, detail="Photo must be a JPG, PNG or WEBP image.")
    ext = config.ALLOWED_IMAGE_TYPES.get(fmt)
    if not ext:
        raise HTTPException(status_code=400, detail="Photo must be a JPG, PNG or WEBP image.")
    return data, ext
