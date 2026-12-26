"""The rules Haq applies, their sources, and every date and money calculation.

No language model is involved in this file.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from .models import Kind, Reading


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    plain: str
    source: str
    url: str
    days: int | None  # calendar days after the payment; None: the shop's own promise
    daily_paise: int = 0


RULE_START = date(2019, 10, 15)  # the day the RBI timelines took effect
MAX_PAISE = 10_00_00_000 * 100  # ₹10 crore: far above any UPI limit, low enough to be safe everywhere

_TAT = "RBI circular DPSS.CO.PD No.629/02.01.014/2019-20, 20 September 2019"
_TAT_URL = "https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=11693"

RULES = {
    Kind.UPI_TRANSFER: Rule(
        "upi-transfer",
        "Failed UPI transfer to a person",
        "If your account was debited and the other person was not credited, the money must come "
        "back within 1 day of the payment. After that, ₹100 is payable for each day of delay, "
        "without anyone having to ask.",
        _TAT,
        _TAT_URL,
        1,
        100_00,
    ),
    Kind.UPI_MERCHANT: Rule(
        "upi-merchant",
        "Failed UPI payment to a shop",
        "If your account was debited and the shop got no confirmation, the money must come back "
        "within 5 days of the payment. After that the bank owes you ₹100 for each day of delay, "
        "without you having to ask.",
        _TAT,
        _TAT_URL,
        5,
        100_00,
    ),
    Kind.IMPS_TRANSFER: Rule(
        "imps-transfer",
        "Failed IMPS transfer",
        "If your account was debited and the other account was not credited, the money must come back within "
        "1 day of the transfer. After that, ₹100 is payable for each day of delay.",
        _TAT,
        _TAT_URL,
        1,
        100_00,
    ),
    Kind.ATM_CASH: Rule(
        "atm-cash",
        "ATM gave no cash",
        "If your account was debited but the ATM did not give the cash, the money must come back within "
        "5 days. After that the bank owes you ₹100 for each day of delay, without you having to ask.",
        _TAT,
        _TAT_URL,
        5,
        100_00,
    ),
    Kind.WALLET_PAYMENT: Rule(
        "wallet-payment",
        "Failed wallet payment",
        "If your wallet was debited and the shop got no confirmation, the money must come back within "
        "1 day. After that, ₹100 is payable for each day of delay. This is for paying a shop that takes the same wallet.",
        _TAT,
        _TAT_URL,
        1,
        100_00,
    ),
    Kind.SHOPPING_REFUND: Rule(
        "shopping-refund",
        "Refund from an online shop",
        "Shops must pay accepted refunds within a reasonable time. No fixed number of days is set, "
        "so Haq holds the shop to the date it gave you. There is no fixed daily compensation.",
        "Consumer Protection (E-Commerce) Rules, 2020",
        "https://fcainfoweb.nic.in/PMS/writereaddata/2021_LS_B_1317.pdf",
        None,
    ),
}

OMBUDSMAN = Rule(
    "rbi-ombudsman",
    "RBI Ombudsman",
    "Complain to your bank first. If 30 days pass without a reply, or you are not satisfied with "
    "the reply, you can complain to the RBI Ombudsman for free. Do it within 90 days after that.",
    "Reserve Bank - Integrated Ombudsman Scheme, 2026",
    "https://www.rbi.org.in/scripts/FS_FAQs.aspx?Id=153",
    30,
)

HELPLINE = Rule(
    "consumer-helpline",
    "National Consumer Helpline",
    "A shop's grievance officer must acknowledge a complaint within 48 hours and settle it within "
    "one month. If that fails, take it to the National Consumer Helpline.",
    "Consumer Protection (E-Commerce) Rules, 2020",
    "https://consumerhelpline.gov.in/",
    30,
)


NATIONAL_HOLIDAYS = {(1, 26), (8, 15), (10, 2)}  # Republic Day, Independence Day, Gandhi Jayanti


def add_working_days(start: date, days: int) -> date:
    """Monday to Friday, without national holidays. State holidays vary, so the true date can be later."""
    d = start
    while days > 0:
        d += timedelta(days=1)
        if d.weekday() < 5 and (d.month, d.day) not in NATIONAL_HOLIDAYS:
            days -= 1
    return d


def deadline(kind: Kind, event: date, reading: Reading | None = None) -> date | None:
    """Last day the money can arrive on time."""
    rule = RULES[kind]
    if rule.days is not None:
        return event + timedelta(days=rule.days)
    if reading is None:
        return None
    if reading.promised_by:
        return reading.promised_by
    if reading.promised_days is None:
        return None
    if reading.promised_working_days:
        return add_working_days(event, reading.promised_days)
    return event + timedelta(days=reading.promised_days)


def days_late(due: date | None, on: date) -> int:
    return max(0, (on - due).days) if due else 0


def compensation(kind: Kind, due: date | None, on: date) -> int:
    """Compensation in paise built up by `on`. For a late refund, pass the day it arrived."""
    return days_late(due, on) * RULES[kind].daily_paise


def escalate_by(kind: Kind, complained_on: date, refused_on: date | None = None) -> date | None:
    """Last safe day to file with the RBI Ombudsman: 90 days after the 30-day wait ends, or after a refusal.

    A later reply from the bank can move this date out, never in. Shops have no such limit.
    """
    return None if kind is Kind.SHOPPING_REFUND else (
        refused_on + timedelta(days=90) if refused_on else complained_on + timedelta(days=30 + 90))


def claim_from(asked_on: date, refused_on: date | None) -> date:
    """First day the RBI Ombudsman will take a compensation claim the bank did not settle."""
    return refused_on or asked_on + timedelta(days=31)


def can_escalate_from(kind: Kind, complained_on: date, refused_on: date | None = None) -> date:
    """First day the next authority will accept the complaint: at once after a refusal, else after 30 (or 31) full days."""
    if refused_on:
        return refused_on
    wait = 31 if kind is Kind.SHOPPING_REFUND else 30
    return complained_on + timedelta(days=wait + 1)
