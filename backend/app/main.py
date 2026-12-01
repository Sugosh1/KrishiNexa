"""KrishiNexa API. Run with:  uvicorn app.main:app --reload --port 8001"""
import asyncio
import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select

from . import config
from .database import SessionLocal, init_db
from .models import User
from .realtime import rooms
from .routers import (
    admin, chats, invoices, listings, notifications, payments, prices, rewards, selections, shop, users, voice, wallet,
)
from .services.escrow import auto_release_due
from .services.listings import close_expired

log = logging.getLogger("krishinexa")


def _close_job():
    db = SessionLocal()
    try:
        closed = close_expired(db)
        released = auto_release_due(db)  # escrow: held payments with no complaint go to the farmer
        if released:
            log.info("Escrow released for listings %s", released)
        return closed
    finally:
        db.close()


async def auto_close_loop():
    """Background job: close listings at closes_at (and notify the farmer); release escrow payments that are due."""
    while True:
        try:
            closed = await asyncio.to_thread(_close_job)
            if closed:
                log.info("Auto-closed listings %s", closed)
        except Exception:  # keep the job alive
            log.exception("auto-close job failed")
        await asyncio.sleep(config.AUTO_CLOSE_INTERVAL_SECONDS)


def seed_if_empty():
    """First start on a fresh host: load the demo data (only when AUTO_SEED=true and there are no users)."""
    if not config.AUTO_SEED:
        return
    db = SessionLocal()
    try:
        has_users = db.scalar(select(func.count(User.id))) > 0
    finally:
        db.close()
    if has_users:
        return
    sys.path.insert(0, str(config.BASE_DIR))
    import seed  # backend/seed.py

    log.info("AUTO_SEED: empty database, loading demo data")
    seed.main()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    seed_if_empty()
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    rooms.loop = asyncio.get_running_loop()
    task = asyncio.create_task(auto_close_loop())
    yield
    task.cancel()


app = FastAPI(
    title=f"{config.APP_NAME} API",
    description="Crop auctions with live bidding. Sign in with email + password; send the token as `Authorization: Bearer <token>`.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith("/uploads/"):
        # Uploaded files are only ever images; never let a browser run them as anything else.
        response.headers["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; sandbox"
    return response


for r in (users.router, listings.router, selections.router, invoices.router, notifications.router, prices.router, shop.router,
          rewards.router, chats.router, voice.router, wallet.router, payments.router, admin.router):
    app.include_router(r)

config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=config.UPLOAD_DIR), name="uploads")


@app.get("/api/health", tags=["meta"])
def health():
    return {"ok": True}


# Serve the built React app (frontend/dist) from the same server, if it has been built.
if config.FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=config.FRONTEND_DIST / "assets"), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
async def spa(full_path: str):
    if full_path.startswith(("api/", "uploads/")):
        return JSONResponse({"detail": "Not found."}, status_code=404)
    index = config.FRONTEND_DIST / "index.html"
    candidate = (config.FRONTEND_DIST / full_path).resolve()
    if full_path and candidate.is_file() and config.FRONTEND_DIST.resolve() in candidate.parents:
        return FileResponse(candidate)
    if index.exists():
        return FileResponse(index)
    return JSONResponse({"detail": "Frontend not built. Run `npm run build` in frontend/ or use the Vite dev server."}, status_code=404)
