"""Shared types. Money is always an integer number of paise."""

from datetime import date
from enum import StrEnum

from pydantic import BaseModel


class Kind(StrEnum):
    UPI_TRANSFER = "upi_transfer"
    UPI_MERCHANT = "upi_merchant"
    UPI_UNKNOWN = "upi_unknown"  # failed UPI payment, person or shop not clear
    IMPS_TRANSFER = "imps_transfer"
    ATM_CASH = "atm_cash"
    WALLET_PAYMENT = "wallet_payment"
    SHOPPING_REFUND = "shopping_refund"
    MONEY_BACK = "money_back"  # money has arrived; may settle an open case
    NOT_A_CLAIM = "not_a_claim"


PAYMENTS = {Kind.UPI_TRANSFER, Kind.UPI_MERCHANT, Kind.UPI_UNKNOWN, Kind.IMPS_TRANSFER, Kind.ATM_CASH, Kind.WALLET_PAYMENT}
CLAIMS = PAYMENTS | {Kind.SHOPPING_REFUND}


class Reading(BaseModel):
    """What a reader understood from one message."""

    kind: Kind
    amount_paise: int | None = None
    event_date: date | None = None
    party: str | None = None
    reference: str | None = None
    promised_days: int | None = None
    promised_working_days: bool = False
    promised_by: date | None = None


class Step(BaseModel):
    """One line of the agent's work, shown to the user."""

    tool: str
    summary: str
    ok: bool = True


def rupees(paise: int) -> str:
    """Format paise the Indian way: 12345600 -> ₹1,23,456."""
    whole, part = divmod(paise, 100)
    s = str(whole)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while head:
            groups.insert(0, head[-2:])
            head = head[:-2]
        s = ",".join([*groups, tail])
    return f"₹{s}" + (f".{part:02d}" if part else "")


def nice_date(d: date) -> str:
    return f"{d.day} {d:%b %Y}"
