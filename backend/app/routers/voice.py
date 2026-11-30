"""Voice assistant endpoints: is it set up, and a single-use Gemini Live token for one session."""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from .. import config
from ..auth import get_optional_user
from ..models import User
from ..ratelimit import RateLimiter
from ..services import voice

router = APIRouter(prefix="/api/voice", tags=["voice assistant"])
token_limiter = RateLimiter(6, 60)


@router.get("/status")
def status():
    return {"enabled": bool(config.GEMINI_API_KEY), "model": config.GEMINI_LIVE_MODEL}


@router.post("/token")
async def token(request: Request, user: User | None = Depends(get_optional_user)):
    who = f"user:{user.id}" if user else f"ip:{request.client.host if request.client else '?'}"
    if not token_limiter.allow(who):
        raise HTTPException(status_code=429, detail="Too many voice sessions started. Please wait a minute.")
    try:
        return await run_in_threadpool(voice.mint_token, user)
    except voice.VoiceUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e)) from None
