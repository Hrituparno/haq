"""Drops anything a model claims to have read that is not in the message."""

from datetime import date

from . import reader
from .models import CLAIMS, Kind, Reading


def ground(r: Reading, text: str, received: date) -> tuple[Reading, list[str]]:
    """Return the reading with unsupported values removed, and the names of what was removed."""
    r, dropped, low = r.model_copy(), [], " ".join(text.lower().split())
    if r.amount_paise is not None and r.amount_paise not in reader.amounts(text):
        r.amount_paise = None
        dropped.append("amount")
    written = reader.dates(text, received)
    if r.event_date and r.event_date not in {d for d, due in written if not due}:
        r.event_date = None
        dropped.append("date")
    if r.promised_by and r.promised_by not in {d for d, due in written if due}:
        r.promised_by = None
        dropped.append("promised date")
    if r.promised_days is not None:
        real = reader.promise(text)
        if real is None or r.promised_days != real[0]:
            r.promised_days = None
            dropped.append("promised days")
        else:
            r.promised_working_days = real[1]
    if r.reference and (len(r.reference) < 4 or r.reference.lower() not in low):
        r.reference = None
        dropped.append("reference")
    if r.party and " ".join(r.party.lower().split()) not in low:
        r.party = None
        dropped.append("name")
    if r.kind in CLAIMS and reader.kind_of(text) is Kind.MONEY_BACK:
        r.kind = Kind.MONEY_BACK
        dropped.append("type")
    return r, dropped
