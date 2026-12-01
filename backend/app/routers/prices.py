from fastapi import APIRouter, HTTPException, Query
from fastapi.concurrency import run_in_threadpool

from ..services import mandi
from ..utils import clean_text

router = APIRouter(prefix="/api/prices", tags=["crop prices"])


@router.get("")
async def state_prices(state: str | None = Query(None, description="State name; default is the home state (Karnataka)")):
    """Today's mandi prices for one state, grouped by district, plus the list of states. ₹ per quintal."""
    try:
        return await run_in_threadpool(mandi.get_prices, clean_text(state, 80) if state else None)
    except mandi.UnknownState:
        raise HTTPException(status_code=404, detail="No prices for that state today.") from None


@router.get("/commodities")
async def commodities():
    """Crop names for the search box."""
    return await run_in_threadpool(mandi.commodity_names)


def _crop(crop: str) -> str:
    crop = clean_text(crop, 60)
    if len(crop) < 2:
        raise HTTPException(status_code=422, detail="Enter a crop name.")
    return crop


@router.get("/search")
async def search(crop: str = Query(..., description="Crop name, e.g. Tomato")):
    """Today's prices of one crop in every state, grouped by district."""
    return await run_in_threadpool(mandi.search, _crop(crop))


@router.get("/history")
async def history(crop: str, state: str | None = None, district: str | None = None, market: str | None = None):
    """Last 7 days of modal prices for the crop: India average, and the given mandi if any."""
    clean = lambda v: clean_text(v, 80) if v else None  # noqa: E731
    return await run_in_threadpool(mandi.history, _crop(crop), clean(state), clean(district), clean(market))


@router.get("/suggest")
async def suggest(crop: str = Query(..., description="Crop being sold"),
                  location: str = Query("", description="Farmer's location; the state is read from it")):
    """Suggested base price: today's average mandi (modal) price for the crop in the farmer's state, ₹ per kg."""
    return await run_in_threadpool(mandi.suggest_price, _crop(crop), clean_text(location, 160))
