"""Letters are filled from the case record. No language model writes any part of them."""

from datetime import date

from . import rules
from .cases import Status, claim_ready, kind, outstanding, owed, returned, status
from .db import Case
from .models import Kind, nice_date, rupees


def letter(c: Case, today: date) -> dict | None:
    """The letter that fits the case now, or None when there is nothing to send."""
    now = status(c, today)
    if now not in (Status.OVERDUE, Status.NO_DATE, Status.ESCALATE, Status.COMPENSATION):
        return None
    shop = kind(c) is Kind.SHOPPING_REFUND
    who = c.party or ("the shop" if shop else "the payee")
    part = shop and bool(c.received_paise) and not c.refunded_on
    amount = rupees(outstanding(c) if part else c.amount_paise or 0)
    ref = f"Reference: {c.reference}\n" if c.reference else ""
    facts = (f"Refund due: {rupees(c.amount_paise or 0)}\nReceived so far: {rupees(returned(c))}\nStill due: {amount}\n" if part
             else f"Amount: {amount}\n")
    facts += f"Date: {nice_date(c.event_date)}\n{ref}"
    sign = "\n\nRegards,\n[Your name]\n[Your phone number]"
    if shop and now in (Status.OVERDUE, Status.NO_DATE):
        late = f"You said the money would arrive by {nice_date(c.due)}. It has not." if c.due else \
            "You have not told me when the money will arrive."
        opening = "My refund has not reached me."
        if part:
            opening = "Only part of my refund has reached me."
        if c.reason == "store_credit":
            opening = "You gave my refund as store credit. I did not agree to that, and I want the money back."
            late = "Please refund the way I paid, and tell me the date."
        elif c.reason == "rejected":
            opening = "You rejected my refund. I don't agree with that decision."
            late = "Please review it. If you still refuse, send me the reason in writing."
        return {"to": f"The grievance officer, {who}", "subject": f"Refund of {amount} not received",
                "body": f"Hello,\n\n{opening}\n\n{facts}\n{late}\n\nPlease send the refund, or its "
                        "bank reference number if you have already sent it. Under the Consumer Protection (E-Commerce) "
                        "Rules, 2020, please acknowledge this complaint within 48 hours and settle it within one month."
                        + sign}
    if shop and now is Status.ESCALATE:
        return {"to": "National Consumer Helpline", "subject": f"{who}: refund of {amount} not paid",
                "body": f"Hello,\n\n{higher_shop(c, who)}\n\n{facts}\nI complained to its "
                        f"grievance officer on {nice_date(c.complained_on)}. {waited(c)} Please help me recover this amount." + sign}
    if shop:
        return None
    pay, to = WORDS[kind(c)]
    pay = pay.format(who=who)
    share = "Please also credit any compensation due under this circular."
    rule, extra = rules.RULES[kind(c)], owed(c, today)
    days = rules.days_late(c.due, min(c.refunded_on or today, today))
    span = f"{days} day{'s' if days != 1 else ''}"
    if now is Status.OVERDUE:
        return {"to": to, "subject": f"Failed payment of {amount} not returned",
                "body": f"Hello,\n\nMy account was debited for {pay}. The money has not come back.\n\n{facts}\nUnder "
                        f"{rule.source}, this had to be reversed by {nice_date(c.due)}. It is now {span} late.\n\nPlease "
                        f"return {amount}. {share} At ₹100 per day, that is {rupees(extra)} as of {nice_date(today)}. Please "
                        "also give me a complaint number." + sign}
    if now is Status.COMPENSATION and c.asked_on:
        if not claim_ready(c, today):
            return None
        reply = f"They refused on {nice_date(c.ask_refused_on)}." if c.ask_refused_on else "More than 30 days have passed without payment."
        return {"to": "RBI Ombudsman (cms.rbi.org.in)", "subject": f"Compensation for late return of {amount}",
                "body": f"Hello,\n\nMy account was debited for {pay}. The money was returned to me late.\n\n{facts}Returned "
                        f"on: {nice_date(c.refunded_on)}\n\nIt was due by {nice_date(c.due)} under {rule.source}, and arrived {span} "
                        f"late. I asked [bank name] for the compensation on {nice_date(c.asked_on)}, complaint number [number]. {reply}"
                        f"\n\nI request any compensation due under this circular. At ₹100 per day, that is {rupees(extra)}." + sign}
    if now is Status.COMPENSATION:
        return {"to": to, "subject": f"Compensation for late return of {amount}",
                "body": f"Hello,\n\nMy account was debited for {pay}. The money was returned to me late.\n\n{facts}Returned "
                        f"on: {nice_date(c.refunded_on)}\n\nUnder {rule.source}, it was due by {nice_date(c.due)}. It arrived "
                        f"{span} late. {share} At ₹100 per day, that is {rupees(extra)}. If it does not apply, please tell me "
                        "why." + sign}
    if now is Status.ESCALATE:
        return {"to": "RBI Ombudsman (cms.rbi.org.in)", "subject": f"Failed payment of {amount} not returned",
                "body": f"Hello,\n\nMy account was debited for {pay}.\n\n{facts}\nThe reversal was due by "
                        f"{nice_date(c.due)} under {rule.source}. I complained to [bank name] on "
                        f"{nice_date(c.complained_on)}, complaint number [number]. {waited(c)}\n\nI request the return of "
                        f"{amount} and any compensation due under this circular. At ₹100 per day, that is {rupees(extra)} as of "
                        f"{nice_date(today)}." + sign}
    return None


WORDS = {
    Kind.UPI_TRANSFER: ("a UPI payment to {who} that did not go through", "Your bank or UPI app"),
    Kind.UPI_MERCHANT: ("a UPI payment to {who} that did not go through", "Your bank or UPI app"),
    Kind.IMPS_TRANSFER: ("an IMPS transfer to {who} that did not go through", "Your bank"),
    Kind.ATM_CASH: ("an ATM withdrawal, but the machine gave me no cash", "The bank that issued your card"),
    Kind.WALLET_PAYMENT: ("a wallet payment to {who} that did not go through", "Your wallet company"),
}


def higher_shop(c: Case, who: str) -> str:
    return {"store_credit": f"{who} gave my refund as store credit. I did not agree to that.",
            "rejected": f"{who} rejected my refund, and I don't agree with that decision."}.get(
        c.reason or "", f"{who} accepted my refund but has not paid all of it." if c.received_paise else
        f"{who} accepted my refund but has not paid it.")


def waited(c: Case) -> str:
    if c.refused_on:
        return f"They refused it on {nice_date(c.refused_on)}, and I am not satisfied with the reply."
    span = "One month has" if kind(c) is Kind.SHOPPING_REFUND else "More than 30 days have"
    return f"{span} passed and the matter is not settled."
