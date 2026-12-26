"""The life of a case. Status is worked out from facts and today's date, never stored as truth."""

import time
from datetime import date
from enum import StrEnum

from . import rules
from .agent import State
from .db import Case, Event
from .models import Kind, Reading, nice_date, rupees


class Status(StrEnum):
    NEEDS_INFO = "needs_info"
    NO_DATE = "no_date"  # shop gave no refund date
    WAITING = "waiting"
    OVERDUE = "overdue"
    COMPLAINED = "complained"
    ESCALATE = "escalate"
    ESCALATED = "escalated"
    COMPENSATION = "compensation"  # money came back late, ₹100 a day may still be owed
    CLOSED = "closed"


_EVENT = {
    Status.WAITING: "Watching for the money.",
    Status.OVERDUE: "The deadline passed. A complaint is ready for you to check.",
    Status.ESCALATE: "No resolution after a full month. You can take this higher.",
    Status.COMPENSATION: "The money came back late, so compensation may still be owed.",
    Status.CLOSED: "Case closed.",
}


def kind(c: Case) -> Kind:
    return Kind(c.kind)


def outstanding(c: Case) -> int:
    """What is still to come back, after any part refund."""
    return 0 if c.refunded_on or c.reached_on else max(0, (c.amount_paise or 0) - (c.received_paise or 0))


def returned(c: Case) -> int:
    """What has come back so far. A closed case may have settled for less than the full amount."""
    if c.received_paise is not None:
        return c.received_paise
    return (c.amount_paise or 0) if c.refunded_on else 0


def owed(c: Case, today: date) -> int:
    """Possible compensation. It stops growing on the day the money comes back."""
    if c.question or c.reached_on:
        return 0
    return rules.compensation(kind(c), c.due, min(c.refunded_on or today, today))


def status(c: Case, today: date) -> Status:
    if c.question:
        return Status.NEEDS_INFO
    if c.reached_on:
        return Status.CLOSED
    if c.refunded_on:
        return Status.COMPENSATION if owed(c, today) and not c.compensated_on and not c.dropped_on else Status.CLOSED
    if c.escalated_on:
        return Status.ESCALATED
    if c.complained_on:
        return Status.ESCALATE if today >= rules.can_escalate_from(kind(c), c.complained_on, c.refused_on) else Status.COMPLAINED
    if c.due is None:
        return Status.NO_DATE
    return Status.OVERDUE if today > c.due else Status.WAITING


def log(c: Case, on: date, text: str) -> None:
    c.events.append(Event(on=on, text=text))


def refresh(c: Case, today: date) -> Status:
    """Note a change of status once, on the day it is first seen."""
    now = status(c, today)
    if now != c.last_status:
        c.last_status = now
        if now in _EVENT:
            log(c, today, _EVENT[now])
    return now


def open_case(workspace: str, s: State) -> Case:
    r = s.reading
    assert r and r.event_date
    c = Case(workspace=workspace, message=s.original or s.text, kind=r.kind, amount_paise=r.amount_paise, event_date=r.event_date,
             date_assumed=s.date_assumed, party=(r.party or "")[:120] or None, reference=(r.reference or "")[:60] or None,
             due=s.due, question=s.question, reason=s.reason, trace=[t.model_dump() for t in s.trace],
             promise=r.model_dump(mode="json", include={"promised_days", "promised_working_days", "promised_by"}))
    log(c, s.today, "Case opened.")
    refresh(c, s.today)
    return c


def next_question(c: Case) -> str | None:
    if c.kind == Kind.UPI_UNKNOWN:
        return "payee"
    return "amount" if c.amount_paise is None else None


def answer(c: Case, value: str, today: date) -> None:
    """Record the user's answer to the open question. Raises ValueError with a message for the user."""
    value = value.strip()
    if c.question == "payee":
        if value not in ("person", "shop"):
            raise ValueError("Choose a person or a shop.")
        c.kind = Kind.UPI_TRANSFER if value == "person" else Kind.UPI_MERCHANT
        log(c, today, f"You said this was paid to a {value}.")
    elif c.question == "amount":
        try:
            paise = round(float(value.replace(",", "").removeprefix("₹")) * 100)
        except (ValueError, OverflowError):
            paise = 0
        if not 0 < paise <= rules.MAX_PAISE:
            raise ValueError("Enter the amount in rupees, for example 1499.")
        c.amount_paise = paise
        log(c, today, f"You said the amount was {rupees(paise)}.")
        if c.kind == Kind.SHOPPING_REFUND and not any((c.promise or {}).get(k) for k in ("promised_days", "promised_by")):
            c.question = "promise"
            return
    elif c.question == "promise":
        if value == "none":
            log(c, today, "You said the shop gave no date.")
        else:
            try:
                by = date.fromisoformat(value)
            except ValueError:
                raise ValueError("Pick the date the shop gave you, or say it gave none.") from None
            if by < c.event_date:
                raise ValueError("That date is before the refund was started.")
            c.promise = {"promised_by": by.isoformat()}
            log(c, today, f"You said the shop promised the money by {nice_date(by)}.")
        c.question = None
    else:
        raise ValueError("This case has no open question.")
    if c.question != "promise":
        c.question = next_question(c) if c.question else None
    if not c.question:
        c.due = rules.deadline(kind(c), c.event_date, Reading(kind=kind(c), **(c.promise or {})))
    refresh(c, today)


def rewind(c: Case, today: date) -> bool:
    """Undo anything dated after `today`, for when the demo date moves back.

    Returns False when the payment itself lies in the future, so the case makes no sense today.
    """
    if c.event_date > today:
        return False
    while c.steps and date.fromisoformat(c.steps[-1]["on"]) > today:
        _take_back(c)
    for name in ("complained_on", "refused_on", "escalated_on", "refunded_on", "reached_on", "compensated_on",
                 "asked_on", "ask_refused_on", "ask_raised_on", "dropped_on"):
        if (d := getattr(c, name)) and d > today:
            setattr(c, name, None)
    c.events[:] = [e for e in c.events if e.on <= today] or [Event(on=today, text="Case opened.")]
    c.last_status = status(c, today)
    return True


def correct(c: Case, r: Reading, today: date) -> None:
    """Replace the facts with the user's own. Raises ValueError if they clash with steps already recorded."""
    assert r.event_date
    if any(d and d < r.event_date for d in (c.complained_on, c.refused_on, c.escalated_on, c.refunded_on, c.reached_on, c.compensated_on)):
        raise ValueError("That date is after a step you already recorded on this case.")
    if c.received_paise is not None:
        if c.refunded_on and c.received_paise == c.amount_paise:
            c.received_paise = r.amount_paise  # it all came back, so the corrected amount did
        elif r.amount_paise and c.received_paise >= r.amount_paise:
            raise ValueError(f"You already recorded {rupees(c.received_paise)} coming back. Undo that first, or enter a higher amount.")
    c.unconfirmed = None
    c.kind, c.amount_paise, c.event_date = r.kind, r.amount_paise, r.event_date
    c.party, c.reference, c.date_assumed, c.question = r.party, r.reference, False, None
    c.promise = {"promised_by": r.promised_by.isoformat()} if r.promised_by else None
    c.due = rules.deadline(r.kind, r.event_date, r)
    log(c, today, "You corrected the details.")
    refresh(c, today)


def _check_day(c: Case, on: date, today: date) -> None:
    if on > today:
        raise ValueError("That date is in the future.")
    if on < c.event_date:
        raise ValueError("That date is before the payment.")


STEP_FIELDS = ("complained_on", "refused_on", "escalated_on", "refunded_on", "reached_on", "compensated_on", "received_paise",
               "asked_on", "ask_refused_on", "ask_raised_on", "dropped_on")
STEP_NAMES = {"complained": "complaint sent", "refused": "complaint refused", "escalated": "taken higher", "refunded": "money back",
              "settled": "money back", "partial": "part of the money back", "reached": "money reached them",
              "compensated": "extra money received", "asked": "asked for the extra", "dropped": "stopped chasing"}


def mark(c: Case, what: str, on: date, today: date, paise: int | None = None) -> None:
    """Record something the user did or saw. Raises ValueError when it does not fit the case."""
    now = status(c, today)
    _check_day(c, on, today)
    if c.complained_on and what in ("refused", "escalated") and on < c.complained_on:
        raise ValueError("That date is before you complained.")
    before = {f: _plain(getattr(c, f)) for f in STEP_FIELDS}
    unpaid = not c.refunded_on and not c.reached_on and now is not Status.NEEDS_INFO
    claim = now is Status.COMPENSATION
    if claim and what in ("refused", "escalated") and c.asked_on and on < c.asked_on:
        raise ValueError("That date is before you asked for the extra money.")
    if what == "asked" and claim and not c.asked_on:
        c.asked_on = on
        log(c, on, "You asked for the extra money.")
    elif what == "refused" and claim and c.asked_on and not c.ask_refused_on and not c.ask_raised_on:
        c.ask_refused_on = on
        log(c, on, "They refused to pay the extra money.")
    elif what == "escalated" and claim and claim_ready(c, today):
        c.ask_raised_on = on
        log(c, on, "You took the claim to the RBI Ombudsman.")
    elif what == "dropped" and claim:
        c.dropped_on = on
        log(c, on, "You chose to stop chasing the extra money.")
    elif what == "complained" and now in (Status.OVERDUE, Status.NO_DATE):
        c.complained_on = on
        log(c, on, "You sent the complaint.")
    elif what == "refused" and now in (Status.COMPLAINED, Status.ESCALATE) and not c.refused_on:
        c.refused_on = on
        log(c, on, "They refused your complaint.")
    elif what == "escalated" and now is Status.ESCALATE:
        c.escalated_on = on
        log(c, on, "You took the complaint higher.")
    elif what == "refunded" and unpaid:
        c.refunded_on = on
        c.received_paise = c.amount_paise
        log(c, on, "The money came back.")
    elif what in ("partial", "settled") and unpaid:
        if kind(c) is not Kind.SHOPPING_REFUND:
            raise ValueError("Only a shop refund can come back in parts.")
        if not paise or not 0 < paise < outstanding(c):
            raise ValueError(f"Enter an amount below {rupees(outstanding(c))}.")
        c.received_paise = (c.received_paise or 0) + paise
        if what == "settled":
            c.refunded_on = on
            log(c, on, f"{rupees(paise)} came back, and you said that is all of it.")
        else:
            log(c, on, f"{rupees(paise)} came back. {rupees(outstanding(c))} is still due.")
    elif what == "reached" and unpaid and kind(c) in (Kind.UPI_TRANSFER, Kind.IMPS_TRANSFER):
        c.reached_on = on
        log(c, on, "The money reached the other person.")
    elif what == "compensated" and now is Status.COMPENSATION:
        c.compensated_on = on
        log(c, on, "You received the compensation.")
    else:
        raise ValueError("That step does not fit this case right now.")
    c.unconfirmed = None  # acting on it means the facts are right
    c.steps = [*(c.steps or []), {"what": what, "on": on.isoformat(), "before": before, "paise": paise, "at": time.time()}]
    refresh(c, today)


def claim_ready(c: Case, today: date) -> bool:
    """Can the claim for the ₹100 a day go to the Ombudsman now?"""
    return bool(c.asked_on and not c.ask_raised_on and today >= rules.claim_from(c.asked_on, c.ask_refused_on))


def just_done(c: Case, what: str, on: date, paise: int | None) -> bool:
    """The same step a moment ago: a double tap, not a second event."""
    last = (c.steps or [None])[-1]
    return bool(last and (last["what"], last["on"], last.get("paise")) == (what, on.isoformat(), paise)
                and time.time() - last.get("at", 0) < 10)


def _plain(v: date | int | None) -> str | int | None:
    return v.isoformat() if isinstance(v, date) else v


def _take_back(c: Case) -> str:
    last = (c.steps or [])[-1]
    for f, v in last["before"].items():
        setattr(c, f, date.fromisoformat(v) if isinstance(v, str) else v)
    c.steps = (c.steps or [])[:-1]
    return last["what"]


def undo(c: Case, today: date) -> None:
    """Take back the last step the user recorded."""
    if not c.steps:
        raise ValueError("There is nothing to undo.")
    log(c, today, f"You undid: {STEP_NAMES[_take_back(c)]}.")
    refresh(c, today)
