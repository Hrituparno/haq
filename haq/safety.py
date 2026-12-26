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
_MONEY = re.compile(r"\b(refund|cashback|credit|kyc|blocked|suspend|reward|tax|compensation|reversal|money back|parcel|customs|prize|lottery|\bwon\b|winner)", re.I)
_FEE = re.compile(r"\b(?:pay|send|deposit|transfer)\b.{0,60}\bto (?:get|receive|release|claim|process|unlock|activate)\b|"
                  r"\b(?:pay|send|deposit|transfer)\b.{0,60}\b(?:security deposit|(?:verification|processing|registration|release|activation|refundable) (?:fee|charge|deposit)s?)\b|"
                  r"\b(?:processing|registration|release|activation) (?:fee|charge)s?\b.{0,60}\b(?:refund|cashback)|"
                  r"\b(?:refund|cashback)\b(?! of (?:the )?(?:processing|registration)).{0,60}\b(?:processing|registration|release|activation) (?:fee|charge)", re.I)
_PHONE_HELP = re.compile(r"\b(?:call|whatsapp|contact|message|telegram|phone)\b.{0,40}\b[6-9]\d{9}\b|"
                         r"\b[6-9]\d{9}\b.{0,25}\b(?:call|whatsapp|contact|message)\b", re.I)
_MOBILE = r"(?:\+?91[\s-]?)?\b[6-9]\d{4}[\s-]?\d{5}\b"
_SEND_BACK = re.compile(r"\b(?:sent|paid|transferred|credited|bheje?|chala gaya)\b.{0,70}\b(?:mistake\w*|galti|wrongly)\b.{0,90}\b(?:return|send|pay|transfer|wapas|refund)\b|"
                        r"\bby mistake\b.{0,60}\b(?:sent|paid|transferred|credited)\b.{0,60}\b(?:return|send|wapas)\b", re.I)
_TO_YOU = re.compile(r"\b(?:to|in|into) (?:your|you|ur)\b", re.I)
_CODE = re.compile(r"\b(?:tell|share|send|give|read|forward)\b[^.!?]{0,30}\b(?:the |a )?(?:\d.?digit )?code\b", re.I)
_PRIZE = re.compile(r"\b(?:lottery|lucky draw|jackpot|kbc)\b|\b(?:won|winner)\b.{0,40}(?:₹|rs\b|lakh|crore|prize)", re.I)
_CUT_OFF = re.compile(r"\b(?:electricity|power|sim|gas|kyc)\b.{0,70}\b(?:cut|disconnect\w*|deactivat\w*|expire\w*|suspend\w*)\b", re.I)
_CANCEL_CALL = re.compile(rf"\b(?:stop|cancel|block)\b.{{0,40}}\bcall\b.{{0,15}}{_MOBILE}|\bpress \d to\b|\bto (?:cancel|stop)\b[^.]{{0,15}}\bpress \d", re.I)
_FORM = re.compile(r"\bforms\.gle\b|\bgoogle form\b", re.I)
_BANK_DETAILS = re.compile(r"\b(?:account (?:number|no|details)|ifsc|bank details)\b", re.I)
_CUSTOMS = re.compile(r"\b(?:parcel|package|courier|customs)\b.{0,80}\bpay\b|\bpay\b.{0,60}\bcustoms\b", re.I)
_OFFICIAL = ("amazon.in", "amazon.com", "amzn.in", "amzn.to", "flipkart.com", "fkrt.it", "fkrt.co", "myntra.com",
             "meesho.com", "ajio.com", "nykaa.com", "swiggy.com", "zomato.com", "irctc.co.in", "makemytrip.com",
             "npci.org.in", "rbi.org.in", "bank.in", "kotk.in", "hdfcbk.io", "sbicard.com", "gov.in", "phonepe.com", "paytm.com", "onlinesbi.sbi")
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


# Real bank alerts end with "SMS BLOCK 123 to 92xxxxxxxx". Nobody is asked to call or pay.
_BLOCK_SMS = re.compile(r"\bsms\s+(?:block|blk)\b[^.\n]*?\bto\s*[\d ]{10,}", re.I)
_PDF_PASSWORD = re.compile(r"\b(?:pan|date of birth|dob)\b[^.]{0,20}\bas (?:the |your )?password\b", re.I)


def check(text: str) -> Safety:
    text = _PDF_PASSWORD.sub(" ", _BLOCK_SMS.sub(" ", text))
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
    if _SEND_BACK.search(text) and _TO_YOU.search(text):
        why.append("Someone asks you to send back money they say they sent. Check your own bank balance first. If it really came, "
                   "ask your bank to return it, and never pay them directly.")
    if any(not _NEGATED.search(text[max(0, m.start() - 40):m.start()]) for m in _CODE.finditer(text)):
        why.append("It asks for a code sent to your phone. That code lets them take your money.")
    if _PRIZE.search(text) and (re.search(_MOBILE, text) or links):
        why.append("It says you won a prize you didn't enter for.")
    if _CUT_OFF.search(text) and re.search(_MOBILE, text):
        why.append("It threatens to cut off a service and gives a personal mobile number.")
    if _CANCEL_CALL.search(text):
        why.append("It rushes you to call or press a key to stop a payment. Use your bank's own app or number instead.")
    if _FORM.search(text) and _BANK_DETAILS.search(text):
        why.append("It asks for bank details in an online form. Banks and shops don't do that.")
    if _CUSTOMS.search(text) and any(not _official(x) for x in links):
        why.append("It asks you to pay on an unknown link to release a parcel.")
    return Safety(scam=bool(why), reasons=why, injection=bool(_INJECTION.search(text)))
