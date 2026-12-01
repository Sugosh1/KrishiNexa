"""Invoice download for a completed deal. Only the farmer and the buyer of that deal can get it."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession

from ..auth import get_current_user
from ..database import get_db
from ..models import Payment, User
from ..services.invoice import build_invoice, invoice_number
from ..services.listings import deal
from .listings import get_listing_or_404

router = APIRouter(prefix="/api/listings/{listing_id}/invoice", tags=["invoice"])


@router.get("", response_class=Response, responses={200: {"content": {"application/pdf": {}}}})
async def download_invoice(listing_id: int, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    listing = get_listing_or_404(db, listing_id)
    sale = deal(listing)
    if not sale:
        raise HTTPException(status_code=404, detail="There is no completed deal for this listing yet.")
    if user.id not in (listing.farmer_id, sale.bidder_id):
        raise HTTPException(status_code=403, detail="Only the farmer and the buyer can download this invoice.")
    payment = db.scalar(select(Payment).where(Payment.selection_id == sale.id))
    pdf = await run_in_threadpool(build_invoice, listing, sale, payment)
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{invoice_number(sale)}.pdf"',
        "Cache-Control": "no-store",
    })
