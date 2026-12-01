"""Mock wallet: a balance per user plus a history of every movement. No real money, no bank.

Amounts are stored in paise (₹1 = 100) so totals never drift. Every change is one SQL UPDATE, so two requests
at the same time can never spend the same rupees twice or push a balance below zero.
"""
from sqlalchemy import update
from sqlalchemy.orm import Session as DBSession

from ..models import User, WalletTxn


def to_paise(rupees: float) -> int:
    return int(round(rupees * 100))


def to_rupees(paise: int) -> float:
    return round(paise / 100, 2)


class NotEnoughMoney(Exception):
    def __init__(self, balance_paise: int):
        self.balance_paise = balance_paise


def _record(db: DBSession, user_id: int, kind: str, amount_paise: int, note: str, payment_id: int | None) -> WalletTxn:
    balance = db.get(User, user_id, populate_existing=True).wallet_paise
    txn = WalletTxn(user_id=user_id, kind=kind, amount_paise=amount_paise, balance_after_paise=balance,
                    note=note, payment_id=payment_id)
    db.add(txn)
    return txn


def credit(db: DBSession, user_id: int, amount_paise: int, kind: str, note: str = "", payment_id: int | None = None) -> WalletTxn:
    db.execute(update(User).where(User.id == user_id).values(wallet_paise=User.wallet_paise + amount_paise))
    return _record(db, user_id, kind, amount_paise, note, payment_id)


def debit(db: DBSession, user_id: int, amount_paise: int, kind: str, note: str = "", payment_id: int | None = None) -> WalletTxn:
    """Take money out, or raise NotEnoughMoney (nothing changes)."""
    done = db.execute(
        update(User).where(User.id == user_id, User.wallet_paise >= amount_paise)
        .values(wallet_paise=User.wallet_paise - amount_paise)
    ).rowcount
    if not done:
        raise NotEnoughMoney(db.get(User, user_id, populate_existing=True).wallet_paise)
    return _record(db, user_id, kind, -amount_paise, note, payment_id)


def txn_view(x: WalletTxn) -> dict:
    from ..utils import iso
    return {"id": x.id, "kind": x.kind, "amount": to_rupees(x.amount_paise), "balance_after": to_rupees(x.balance_after_paise),
            "note": x.note, "payment_id": x.payment_id, "created_at": iso(x.created_at)}
