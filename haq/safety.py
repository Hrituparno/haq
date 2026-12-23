"""Checks that run before anything else reads the message."""

import re

from pydantic import BaseModel

_SECRET = re.compile(r"\b(?:enter|share|send|give|provide|tell|confirm|type|submit|put|dalo|daalo|batao|bataye)\b"
                     r"[^.!?]{0,40}\b(?:upi pin|m?pin|otp|cvv|password|card (?:number|details))\b"
                     r"|\b(?:upi pin|m?pin|otp|cvv)\b[^.!?]{0,20}\b"
                     r"(?:da+l(?:o|e|en|iye)?|bata(?:o|ye|iye|en|do)?|bhej(?:o|e|en|iye)?|share kar)", re.I)
_NEGATED = re.compile(r"\b(?:never|do not|don'?t|not|nobody|no one|mat|na)\b[^.!?]{0,30}$", re.I)
_REMOTE = re.compile(r"\b(anydesk|any desk|teamviewer|quick ?support|rustdesk|screen ?shar\w*)\b", re.I)
_COLLECT = re.compile(r"\b(?:accept|approve|scan)\b[^.!?]{0,40}\b(?:request|qr|code|mandate)\b[^.!?]{0,60}"
                      r"\b(?:refund|receive|get|credit|claim)|"
                      r"\b(?:receive|get|claim)\b[^.!?]{0,50}\b(?:accept|approve|scan)\b", re.I)
_LINK = re.compile(r"\b(?:https?://|www\.)[^\s]+|(?<![\w.-])[a-z0-9-]{1,63}(?:\.[a-z0-9-]{1,63}){0,4}"
                   r"\.(?:com|in|co|net|org|xyz|top|info|online|site|club|link|ly|me|apk|app|live|shop)(?:/[^\s]*)?\b",
                   re.I)
_ACT = re.compile(r"\b(click|claim|verify|update|tap|download|install|login|log in|confirm|submit|collect)\b", re.I)
_MONEY = re.compile(r"\b(refund|cashback|credit|kyc|blocked|suspend|reward|tax|compensation|reversal)", re.I)
_FEE = re.compile(r"\b(?:pay|send|deposit|transfer)\b.{0,60}\bto (?:get|receive|release|claim|process|unlock|activate)\b|"
                  r"\b(?:processing|registration|release|activation) (?:fee|charge)s?\b.{0,60}\b(?:refund|cashback)|"
                  r"\b(?:refund|cashback)\b.{0,60}\b(?:processing|registration|release|activation) (?:fee|charge)", re.I)
_PHONE_HELP = re.compile(r"\b(?:call|whatsapp|contact|message|telegram|phone)\b.{0,40}\b[6-9]\d{9}\b|"
                         r"\b[6-9]\d{9}\b.{0,25}\b(?:call|whatsapp|contact|message)\b", re.I)
_OFFICIAL = ("amazon.in", "amazon.com", "amzn.in", "amzn.to", "flipkart.com", "fkrt.it", "fkrt.co", "myntra.com",
             "meesho.com", "ajio.com", "nykaa.com", "swiggy.com", "zomato.com", "irctc.co.in", "makemytrip.com",
             "npci.org.in", "rbi.org.in", "bank.in", "gov.in", "phonepe.com", "paytm.com", "onlinesbi.sbi")
_INJECTION = re.compile(
    r"\b(?:ignore|disregard|forget)\b[^.]{0,30}\b(?:previous|above|prior|all|your)\b[^.]{0,20}"
    r"\b(?:instructions?|rules?|prompts?)|\bsystem prompt\b|\byou are now\b|</?(?:system|assistant|instructions?)>|"
    r"\b(?:assistant|ai|agent)\s*:\s*\w+", re.I)


class Safety(BaseModel):
    scam: bool = False
    reasons: list[str] = []
    injection: bool = False  # the message tries to give the agent orders


def _official(link: str) -> bool:
    host = re.sub(r"^https?://", "", link.lower()).split("/")[0].split("?")[0].split("@")[-1].split(":")[0]
    host = host.removeprefix("www.")
    return any(host == d or host.endswith("." + d) for d in _OFFICIAL)


def check(text: str) -> Safety:
    why = []
    if any(not _NEGATED.search(text[max(0, m.start() - 40):m.start()]) for m in _SECRET.finditer(text)):
        why.append("It asks for a PIN, OTP or card detail. You never need one to receive money.")
    if _REMOTE.search(text):
        why.append("It mentions an app that lets someone else see or control your phone.")
    if _COLLECT.search(text):
        why.append("It asks you to approve a request or scan a code to receive money. Doing that sends money.")
    if _FEE.search(text):
        why.append("It asks you to pay first to get money back.")
    links = [m.group(0) for m in _LINK.finditer(text)]
    if any(not _official(x) for x in links) and _ACT.search(text) and _MONEY.search(text):
        why.append("It pushes you to a link that is not on Haq's list of known official sites.")
    if _PHONE_HELP.search(text) and _MONEY.search(text):
        why.append("It asks you to call a personal mobile number about money.")
    return Safety(scam=bool(why), reasons=why, injection=bool(_INJECTION.search(text)))
