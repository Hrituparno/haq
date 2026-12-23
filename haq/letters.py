"""Letters are filled from the case record. No language model writes any part of them."""

from datetime import date

from . import rules
from .cases import Status, kind, owed, status
from .db import Case
from .models import Kind, nice_date, rupees


def letter(c: Case, today: date) -> dict | None:
    """The letter that fits the case now, or None when there is nothing to send."""
    now = status(c, today)
    if now not in (Status.OVERDUE, Status.NO_DATE, Status.ESCALATE, Status.COMPENSATION):
        return None
    shop = kind(c) is Kind.SHOPPING_REFUND
    who = c.party or ("the shop" if shop else "the payee")
    amount = rupees(c.amount_paise or 0)
    ref = f"Reference: {c.reference}\n" if c.reference else ""
    facts = f"Amount: {amount}\nDate: {nice_date(c.event_date)}\n{ref}"
    sign = "\n\nRegards,\n[Your name]\n[Your phone number]"
    if shop and now in (Status.OVERDUE, Status.NO_DATE):
        late = f"You said the money would arrive by {nice_date(c.due)}. It has not." if c.due else \
            "You have not told me when the money will arrive."
        return {"to": f"The grievance officer, {who}", "subject": f"Refund of {amount} not received",
                "body": f"Hello,\n\nMy refund has not reached me.\n\n{facts}\n{late}\n\nPlease send the refund, or its "
                        "bank reference number if you have already sent it. Under the Consumer Protection (E-Commerce) "
                        "Rules, 2020, please acknowledge this complaint within 48 hours and settle it within one month."
                        + sign}
    if shop and now is Status.ESCALATE:
        return {"to": "National Consumer Helpline", "subject": f"{who}: refund of {amount} not paid",
                "body": f"Hello,\n\n{who} accepted my refund but has not paid it.\n\n{facts}\nI complained to its "
                        f"grievance officer on {nice_date(c.complained_on)}. One month has passed and the matter is not "
                        "settled. Please help me recover this amount." + sign}
    if shop:
        return None
    rule, extra = rules.RULES[kind(c)], owed(c, today)
    days = rules.days_late(c.due, min(c.refunded_on or today, today))
    span = f"{days} day{'s' if days != 1 else ''}"
    if now is Status.OVERDUE:
        return {"to": "Your bank or UPI app", "subject": f"Failed UPI payment of {amount} not returned",
                "body": f"Hello,\n\nMy account was debited for a UPI payment to {who} that did not go through. The money "
                        f"has not come back.\n\n{facts}\nUnder {rule.source}, this had to be reversed by "
                        f"{nice_date(c.due)}. It is now {span} late.\n\nPlease return {amount} and credit the "
                        f"compensation of ₹100 per day, which is {rupees(extra)} as of {nice_date(today)}. Please also "
                        "give me a complaint number." + sign}
    if now is Status.COMPENSATION:
        return {"to": "Your bank or UPI app", "subject": f"Compensation for late return of {amount}",
                "body": f"Hello,\n\nA failed UPI payment to {who} was returned to me late.\n\n{facts}Returned on: "
                        f"{nice_date(c.refunded_on)}\n\nUnder {rule.source}, it was due by {nice_date(c.due)}. It "
                        f"arrived {span} late, so {rupees(extra)} is payable at ₹100 per day. I have not received it. "
                        "Please credit it, or tell me why it does not apply." + sign}
    if now is Status.ESCALATE:
        return {"to": "RBI Ombudsman (cms.rbi.org.in)", "subject": f"Failed UPI payment of {amount} not returned",
                "body": f"Hello,\n\nMy account was debited for a UPI payment to {who} that did not go through.\n\n{facts}\n"
                        f"The reversal was due by {nice_date(c.due)} under {rule.source}. I complained to my bank, "
                        f"[bank name], on {nice_date(c.complained_on)}, complaint number [number]. More than 30 days "
                        f"have passed and the matter is not settled.\n\nI request the return of {amount} and "
                        f"compensation of {rupees(extra)} as of {nice_date(today)}." + sign}
    return None
