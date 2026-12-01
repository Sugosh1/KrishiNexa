"""Mock wallet: add money, withdraw, see the history. No bank, no checks: adding ₹100 credits ₹100."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession

from .. import config
from ..auth import get_current_user
from ..database import get_db
from ..models import Payment, User, WalletTxn
from ..services import wallet

router = APIRouter(prefix="/api/wallet", tags=["wallet"])


class AmountIn(BaseModel):
    amount: float = Field(allow_inf_nan=False)


def _amount(body: AmountIn) -> int:
    if body.amount < 1:
        raise HTTPException(status_code=400, detail={"message": "Enter at least ₹1.", "field": "amount"})
    if body.amount > config.WALLET_MAX_TXN:
        raise HTTPException(status_code=400, detail={
            "message": f"At most ₹{config.WALLET_MAX_TXN:,.0f} at a time.", "field": "amount"})
    return wallet.to_paise(body.amount)


def summary(db: DBSession, user: User) -> dict:
    db.refresh(user)
    txns = db.scalars(select(WalletTxn).where(WalletTxn.user_id == user.id).order_by(WalletTxn.id.desc()).limit(100)).all()
    held = db.scalars(select(Payment.amount_paise).where(Payment.buyer_id == user.id,
                                                         Payment.status.in_(("PAYMENT_HELD", "DISPUTED")))).all()
    incoming = db.scalars(select(Payment.amount_paise).where(Payment.farmer_id == user.id,
                                                             Payment.status.in_(("PAYMENT_HELD", "DISPUTED")))).all()
    return {
        "balance": wallet.to_rupees(user.wallet_paise),
        "held_by_me": wallet.to_rupees(sum(held)),        # paid by me, waiting in escrow
        "coming_to_me": wallet.to_rupees(sum(incoming)),  # paid to me, waiting in escrow
        "txns": [wallet.txn_view(x) for x in txns],
        "max_txn": config.WALLET_MAX_TXN,
    }


@router.get("")
def get_wallet(user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    return summary(db, user)


@router.post("/deposit")
def deposit(body: AmountIn, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    paise = _amount(body)
    db.refresh(user)
    if user.wallet_paise + paise > wallet.to_paise(config.WALLET_MAX_BALANCE):
        raise HTTPException(status_code=400, detail={
            "message": f"A wallet can hold at most ₹{config.WALLET_MAX_BALANCE:,.0f}.", "field": "amount"})
    wallet.credit(db, user.id, paise, "deposit", "Added money")
    db.commit()
    return summary(db, user)


@router.post("/withdraw")
def withdraw(body: AmountIn, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    paise = _amount(body)
    try:
        wallet.debit(db, user.id, paise, "withdraw", "Withdrawn to bank (simulated)")
    except wallet.NotEnoughMoney as e:
        db.rollback()
        raise HTTPException(status_code=400, detail={
            "message": f"You only have ₹{wallet.to_rupees(e.balance_paise):,.2f} in your wallet.", "field": "amount"})
    db.commit()
    return summary(db, user)
