"""The awkward messages: not a plain claim, but someone still needs an answer.

Each one ends in a question that changes what happens next, or in plain advice.
Everything here is ordinary code, so it works the same with any reader.
"""

import re
from datetime import date

from pydantic import BaseModel, Field

from . import reader
from .models import CLAIMS, PAYMENTS, Kind, Reading, rupees


class Answers(BaseModel):
    """What the user already told Haq about this message. Nothing is saved until the questions are settled."""

    debited: str | None = Field(None, pattern="^(yes|no|unsure)$")
    whose: str | None = Field(None, pattern="^(mine|theirs)$")
    store_credit: str | None = Field(None, pattern="^(yes|no)$")
    rejected: str | None = Field(None, pattern="^(yes|no)$")
    paid_on: date | None = None
    twice: str | None = Field(None, max_length=60)
    which: list[int] | None = Field(None, max_length=10)
    trouble: str | None = Field(None, pattern="^(failed|refund|fine)$")
    same: str | None = Field(None, pattern="^(yes|no)$")


class Advice(BaseModel):
    title: str
    steps: list[str]
    urgent: bool = False
    form: bool = False  # offer the form, for messages Haq could not read
    forward: str | None = None  # words the user can send to someone else
    source: str | None = None
    url: str | None = None


_NPCI = "https://npci.org.in/what-we-do/upi/dispute-redressal-mechanism"
_NOT_COVERED = "Haq doesn't track these, so it can't give you a deadline."
_RELATIVE = (r"(?:friend|brother|sister|mother|father|mom|mum|dad|mummy|papa|wife|husband|son|daughter|cousin|uncle|aunt(?:y|ie)?|"
             r"roommate|flatmate|colleague|neighbou?r|boss|bhai|didi)")

_CUT = r"(?:debited|deducted|cut|charged|taken|took|gone)"
_UNAUTHORISED = re.compile(
    r"\bi\s+(?:have\s+)?(?:never|did\s?n[o']?t|did not)\s+(?:make|made|do|did|done|authori[sz]ed?|approved?|initiated?)\s+(?:(?:this|the|any|that|such|it|these)\b\s*)?(?:(?:rs\.?|₹|inr)\s*[\d,.]+\s*)?(?:upi\s*)?(?:payment|transaction|transfer|debit|txn|it\b|this\b|$)|"
    r"\bwithout my (?:permission|knowledge|consent|approval)\b|\b(?:not|never) (?:made|done|authori[sz]ed) by me\b|"
    r"\bmaine (?:nahi+n?|kabhi nahi+n?)\s+ki[ya]a?\b|\bunauthori[sz]ed (?:payment|transaction|debit|transfer)\b(?!\s*[?:,])", re.I)
_BANK_FOOTER = re.compile(r"\bif wrong|\bif incorrect|\bin case of\b|\bif (?:this is |it is |it's )?(?:not|un\w+)|\bnot you\b|\breport unauthori[sz]ed|\bfor unauthori[sz]ed", re.I)
_WRONG_ID = re.compile(
    r"\bwrong (?:upi|person|number|account|id|contact|qr|vpa|mobile|phone|one)\b|\bto the wrong\b|\bgalti se\b.{0,60}\b(?:bhej|chal|kar)|"
    r"\b(?:sent|paid|transferred)\b.{0,50}\bby mistake\b|\bby mistake\b.{0,30}\b(?:sent|paid|transferred)\b", re.I)
_TWICE = re.compile(r"\btwice\b|\btwo times\b|\b2 times\b|\bdouble (?:payment|debit|charge|deduct\w*)|\bdo baar\b|\bcharged? again\b", re.I)
_FASTAG = re.compile(r"\bfast?\s?tag\b", re.I)
_COMPLAINT = re.compile(r"\b(?:wrong(?:ly)?|extra|twice|two times|double|failed|did\s?n'?t|not|without|but|even though|still|despite)\b", re.I)
_AUTOPAY = re.compile(r"\bauto\s?-?pay\b|\bauto\s?-?debit\b|\b(?:e-?)?mandate\b|\bstanding instruction\b|\bsubscription\b", re.I)
_CANCELLED = re.compile(r"\b(?<!be )cancell?ed\b|\bstopped\b|\brevoked\b|\bunsubscribed\b", re.I)
_BOTH = re.compile(r"\b(?:both|all (?:of them|three|four)|each)\b", re.I)
_ONLY_PART = re.compile(r"\bonly\b[^.]{0,25}\d|\d[\d,.]*\s+only\b", re.I)
_OUT_OF = re.compile(r"\b(?:out of|of my|instead of|of the|but)\b[^.]{0,30}\d", re.I)
_SENT_ME = re.compile(r"\b(?:sent|transferred|paid|bheje?|send)\s+(?:it to )?me\b|\bmujhe\b.{0,40}\bbhej|\bto my account\b.{0,40}\bnot (?:received|credited)", re.I)
_THEIRS = re.compile(rf"\bmy {_RELATIVE}'?s\b.{{0,40}}\b(?:payment|transfer|money|account|transaction|upi)\b|"
                     rf"\b(?:his|her|their|uska|uske|unke)\b(?: \w+){{0,2}} (?:money|account|bank|paise|khate)\b.{{0,40}}\b{_CUT}\b", re.I)
_CARD = re.compile(r"\b(?:credit|debit)\s?card\b|\bmy card\b|\bcard ending\b", re.I)
_OTHER_BANK = re.compile(r"\b(?:neft|rtgs|cheque|net ?banking)\b", re.I)
_LOCAL_SHOP = re.compile(r"\b(?:advance|deposit|token money)\b", re.I)
_KEEPING = re.compile(r"\b(?:not|refus\w+|won'?t|isn'?t|never)\b.{0,30}\b(?:return\w*|refund\w*|giv\w+|pay\w*)\b|\brefus\w+\b|\bkeeping\b", re.I)
_LANDLORD = re.compile(r"\b(?:landlord|rent|flat|pg)\b", re.I)
_CREDIT = re.compile(
    r"\bstore credits?\b|\bgift card\b|\b(?:credited|added|refunded|issued)\b.{0,40}\b(?:wallet|credits|voucher|supercoins|"
    r"amazon pay balance|coupon)\b", re.I)
_REJECTED = re.compile(
    r"\b(?:refund|return)\b.{0,70}\b(?:reject(?:ed)?|denied|declined|not (?:approved|accepted|eligible)|unable to approve)\b|"
    r"\b(?:reject(?:ed)?|denied|declined|unable to approve|cannot approve|can'?t approve)\b.{0,50}\b(?:refund|return)\b", re.I)
_BANK_SMS = re.compile(r"\b(?:debited|deducted)\b", re.I)
_ENDS_WELL = re.compile(r"(?:[.!?)\d]|\bfailed|\bupi|\bbank)\s*$", re.I)
_DOTS = re.compile(r"(?:\.\.\.|…|read more|\bsee more)\s*$", re.I)

# Broad on purpose: it only leads to a question, never to a claim
_WORRY = re.compile(
    r"\b(?:stuck|missing|issue|problem|error|never|nothing|where is|still|waiting|unknown|complain\w*|lost|vanished|disappeared|wrong|why|"
    r"not|cannot|nahi+n?|failed?|help|incomplete|unsuccessful|dispute)\b|n['’]t\b|\?", re.I)
_NOT_ABOUT_THIS = re.compile(r"[^.!?\n]*(?:\bnot you\b|\bnot done by\b|\bif not\b|\bnever share\b|\bdo not (?:share|disclose|reply)\b|\bin case\b)[^.!?\n]*[.!?]?", re.I)

QUESTIONS = {
    "trouble": "I'm not sure what went wrong here.",
    "debited": "The message says it failed, but not whether money left your account.",
    "whose": "This may be someone else's payment.",
    "store_credit": "The refund came as store credit, not money.",
    "rejected": "The shop said no to this refund.",
    "paid_on": "I can't use the date in this message.",
    "twice": "This says you were charged twice.",
    "which": "There is more than one payment here.",
    "same": "You may already have this payment.",
}


def foreign_script(text: str) -> bool:
    letters = [ch for ch in text if ch.isalpha()]
    return len(letters) > 8 and sum(ord(ch) > 0x2FF for ch in letters) / len(letters) > 0.3


def unsure(text: str) -> bool:
    """Money moved and the person sounds worried, but no rule fits. Better to ask than to say nothing is owed."""
    rest = _NOT_ABOUT_THIS.sub(" ", reader.body(text))
    moved = reader.DEBITED.search(rest) or re.search(r"\brefund", rest, re.I)
    return bool(moved and reader.amounts(rest) and _WORRY.search(rest) and not reader.no_loss(rest)
                and not re.search(r"\bsuccess\w*\b", re.sub(r"unsuccess\w*|not success\w*", "", rest, flags=re.I), re.I))


def cut_off(text: str) -> bool:
    t = text.strip()
    if _DOTS.search(t):
        return bool(_BANK_SMS.search(t))
    return bool(_BANK_SMS.search(t) and reader.amounts(t) and re.search(r"\b(?:a/?c|account)\b", t, re.I)
                and re.search(r"\bto\s+[A-Z][\w ]{0,30}$", t) and not _ENDS_WELL.search(t) and "ref" not in t.lower())


def topic(text: str, kind: Kind, original: str | None = None) -> str | None:
    """The kind of trouble this is, when it is one Haq explains but does not track."""
    own_words = not _BANK_FOOTER.search(text)
    lost = bool(re.search(rf"\b{_CUT}\b|\bdebit\b(?!\s*card)|\bkat\s?ga|\bpaid\b", text, re.I))
    failed = bool(reader.FAILED.search(text))
    if own_words and _UNAUTHORISED.search(text):
        return "unauthorised"
    if kind is Kind.MONEY_BACK and not _ONLY_PART.search(text):
        return None
    if _WRONG_ID.search(text) and not failed:
        return "wrong_id"
    if _FASTAG.search(text):
        return "fastag" if _COMPLAINT.search(text) and own_words and kind is not Kind.SHOPPING_REFUND else None
    if _AUTOPAY.search(text) and _CANCELLED.search(text) and lost and kind is not Kind.SHOPPING_REFUND:
        return "autopay"
    if len(reader.amounts(text)) > 1 and _ONLY_PART.search(text) and _OUT_OF.search(text):
        if re.search(r"\batm\b", text, re.I):
            return "atm_part"
        if re.search(r"\brefund", text, re.I):
            return "part_refund"
    if _BOTH.search(text) and failed and len(reader.amounts(text)) > 1 and kind is not Kind.SHOPPING_REFUND:
        return "one_at_a_time"
    if _SENT_ME.search(text) and failed and not reader.SHOP.search(text):
        return "receiver"
    if kind in CLAIMS:
        return None
    if _CARD.search(text) and lost and failed:
        return "card"
    if _OTHER_BANK.search(text) and lost and failed:
        return "other_bank"
    if _LOCAL_SHOP.search(text) and _KEEPING.search(text) and not _LANDLORD.search(text):
        return "local_shop"
    if foreign_script(reader.tidy(original or text)) and not reader.no_loss(text):
        return "language"
    if cut_off(text):
        return "cut_off"
    return None


def question(text: str, r: Reading, a: Answers, received: date, assume_date: bool) -> str | None:
    """The one thing to settle before anything is saved, or None."""
    failed_payment = r.kind in PAYMENTS
    if a.which is None and len(split(text, received)) > 1:
        return "which"
    if _TWICE.search(text) and r.kind is not Kind.MONEY_BACK and not a.twice and reader.amounts(text) and (
            reader.UPI.search(text) or reader.SHOP.search(text) or re.search(rf"\b{_CUT}\b", text, re.I)):
        return "twice"
    if failed_payment and a.whose is None and _THEIRS.search(text):
        return "whose"
    if a.store_credit is None and _CREDIT.search(text) and re.search(r"\brefund", text, re.I) and r.kind in (
            Kind.SHOPPING_REFUND, Kind.MONEY_BACK) and not re.search(r"\bnot (?:been )?credited", text, re.I):
        return "store_credit"
    if a.rejected is None and _REJECTED.search(text) and (reader.SHOP.search(text) or re.search(r"\border\b", text, re.I)):
        return "rejected"
    if a.debited is None and r.kind is Kind.NOT_A_CLAIM and reader.failed_without_debit(text):
        return "debited"
    if a.trouble is None and r.kind is Kind.NOT_A_CLAIM and unsure(text):
        return "trouble"
    if a.paid_on is None and not assume_date and r.event_date is None and (
            failed_payment or r.kind is Kind.SHOPPING_REFUND) and (failed_payment or reader.unusable_date(text, received)):
        return "paid_on"
    return None


def apply(text: str, r: Reading, a: Answers, received: date) -> tuple[Reading, str | None]:
    """Fold the user's answers into the reading. Returns the reading and an advice topic, if an answer ends it."""
    if a.debited in ("no", "unsure"):
        return r, "not_debited" if a.debited == "no" else "check_statement"
    if a.whose == "theirs":
        return r, "other_person"
    if a.store_credit == "yes":
        return r, "store_credit_ok"
    if a.rejected == "no":
        return r, "left_alone"
    if a.trouble == "fine":
        return r, "left_alone"
    if (a.debited == "yes" or a.trouble == "failed") and r.kind is Kind.NOT_A_CLAIM:
        r = reader.read(text, received, reader.payment_kind(text))
    if a.twice:
        r = reader.read(text, received, reader.payment_kind(text))
        r.reference = a.twice
    if a.trouble == "refund":
        r = reader.read(text, received, Kind.SHOPPING_REFUND)
    if a.store_credit == "no" or a.rejected == "yes":
        r = reader.read(text, received, Kind.SHOPPING_REFUND)
        r.promised_days = r.promised_by = None
    if a.paid_on:
        r = r.model_copy(update={"event_date": a.paid_on})
    return r, None


def split(text: str, received: date) -> list[str]:
    """The separate failed payments in one message. One item, the whole text, when there is only one."""
    for pattern in (r"\n\s*\n", r"\n", r"(?<!\brs)(?<!\bno)[.;]\s+(?=[A-Z₹\d])"):
        parts = [p.strip() for p in re.split(pattern, text, flags=re.I) if p.strip()]
        if len(parts) < 2:
            continue
        found, seen = [], set()
        for p in parts:
            r = reader.read(p, received)
            if r.kind in PAYMENTS and r.amount_paise and (key := (r.amount_paise, r.event_date, r.party, r.reference)) not in seen:
                seen.add(key)
                found.append(p)
        if len(found) > 1:
            return found[:10]
    return [text]


def options(text: str, received: date) -> list[dict]:
    out = []
    for p in split(text, received):
        r = reader.read(p, received)
        out.append({"amount": rupees(r.amount_paise or 0), "party": r.party, "date": r.event_date})
    return out


def advice(name: str, text: str, r: Reading | None) -> Advice:
    amount = rupees(r.amount_paise) if r and r.amount_paise else None
    if not amount and (found := reader.amounts(text)):
        amount = rupees(found[0])
    match name:
        case "unauthorised":
            return Advice(title="Report this to your bank today", urgent=True, steps=[
                "Call the number on your card or in your bank's app. Say you did not make this payment, and ask them to block "
                "UPI on your account.",
                "Call the cybercrime helpline on 1930, or report it at cybercrime.gov.in.",
                "Write down the complaint number and the time. The longer you wait, the more of the loss may be yours.",
            ], source="RBI circular on unauthorised transactions, 6 July 2017",
                url="https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=11040")
        case "wrong_id":
            return Advice(title="This payment went through, so it isn't a failed one", steps=[
                "If you can reach the person who got it, ask them to send it back.",
                "Raise a complaint on this payment in your UPI app, then with your bank.",
                "If they don't settle it, complain to NPCI.",
                "I found no official deadline for getting this money back, so I can't promise you one.",
            ], source="NPCI: how UPI complaints work", url=_NPCI)
        case "fastag":
            return Advice(title="Your FASTag bank handles this", steps=[
                "Open the app of the bank that issued your FASTag and dispute the toll charge.",
                "Give the toll plaza, the date and the time.", _NOT_COVERED])
        case "autopay":
            return Advice(title="Stop the autopay first", steps=[
                "Open Autopay or Mandates in your UPI app and cancel this one there, so it can't charge you again.",
                "Ask the company for a refund. Send proof that you had cancelled.",
                "If it refuses, complain to your bank with the same proof.", _NOT_COVERED])
        case "receiver":
            return Advice(title="The sender has to raise this", steps=[
                "The money left the sender's account, so the sender's bank or UPI app must trace it.",
                "Send them the message below. They can also add the payment to Haq on their own phone.",
            ], forward=f"Hi, the {amount or 'money'} you sent me by UPI has not reached me. Please check your bank statement. If it "
                       "was debited and not returned, raise a complaint in your UPI app or with your bank, and ask for a complaint "
                       "number.")
        case "other_person":
            return Advice(title="They have to raise this one", steps=[
                "Only the person whose account was debited can complain to the bank.",
                "They can add this payment to Haq on their own phone."])
        case "card":
            return Advice(title="Haq doesn't track card payments yet", steps=[
                "Ask the shop whether the payment reached them. If not, ask for written confirmation.",
                "Dispute the charge in your bank's app, or call the number on your card.",
                "Keep the order number and the message that says it failed."])
        case "other_bank":
            return Advice(title="Haq doesn't track this kind of transfer yet", steps=[
                "Ask your bank to trace the transfer. Give the reference number, the date and the amount.",
                "Get a complaint number.",
                "If 30 days pass without a reply, you can complain to the RBI Ombudsman for free."])
        case "local_shop":
            return Advice(title="Haq only covers online shops", steps=[
                "Ask the shop in writing, such as on WhatsApp, and keep the receipt.",
                "If it still refuses, call the National Consumer Helpline on 1915."],
                source="National Consumer Helpline", url="https://consumerhelpline.gov.in/")
        case "language":
            return Advice(title="I can't read this language yet", form=True, steps=[
                "I read English and everyday Hindi. This message may be in another language, or use words I don't know.",
                "I may have missed signs of a scam too. Don't share a PIN or OTP, or tap any link in it.",
                "If money left your account, enter the details yourself."])
        case "cut_off":
            return Advice(title="This message looks cut off", form=True, steps=[
                "Open the full message, copy all of it and paste it again.",
                "Or enter the details yourself."])
        case "one_at_a_time":
            return Advice(title="Add these one at a time", form=True, steps=[
                "I see more than one failed payment here, but I can't tell which details belong to which.",
                "Paste the bank message for each payment, or enter each one yourself."])
        case "atm_part":
            return Advice(title="Add the missing cash", form=True, steps=[
                "The ATM gave you part of the money, so the missing part is what you can claim.",
                "Choose ATM gave no cash, and enter only the missing amount."])
        case "part_refund":
            return Advice(title="Add the part you're still owed", form=True, steps=[
                "The shop sent only part of your refund.",
                "If this refund is already in Haq, open it and tap The money came back. If not, enter the amount still missing."])
        case "not_debited":
            return Advice(title="Then nothing is owed", steps=["No money left your account, so there is nothing to get back.",
                          "If it shows up on your statement later, add it then."])
        case "check_statement":
            return Advice(title="Check your bank statement first", steps=[
                f"Look for {amount or 'this payment'} on the day you paid.",
                "If it left your account and hasn't come back, add this message again and choose Yes."])
        case "store_credit_ok":
            return Advice(title="Nothing to chase", steps=["You agreed to store credit and the shop has given it."])
        case "left_alone":
            return Advice(title="Okay, I'll leave it", steps=["Nothing was saved. You can add this message again if you change your mind."])
    raise ValueError(name)
