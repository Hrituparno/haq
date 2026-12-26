"""The built-in reader: turns a message into a Reading without a language model.

It is the default on free hosting, the fallback when a model fails, and the
baseline a model has to beat in evals/.
"""

import re
import unicodedata
from datetime import date, timedelta

from .models import Kind, Reading
from .rules import MAX_PAISE

_MONTHS = {m: i for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
_MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"

_NUM = r"(\d[\d,]{0,19}(?:\.\d{1,4})?)"
_BIG = {"lakh": 100_000, "lac": 100_000, "crore": 10_000_000, "cr": 10_000_000, "k": 1000, "thousand": 1000, "hazaar": 1000, "hazar": 1000}
_TIMES = r"(?:\s*(lakh|lac|crore|cr|k|thousand|hazaar|hazar)s?\b)"
_AMOUNT = re.compile(
    rf"(?:₹|\brs\.?|\binr|\brupees\b)\s*{_NUM}{_TIMES}?|(?<![-/.\d])\b{_NUM}{_TIMES}|(?<![-/.\d])\b{_NUM}(?<!,)\s*(?:/-|rs\b|inr\b|rupees\b|rupa(?:ye|iye|y)\b|bucks\b)|"
    # SBI writes "debited by 1850.0" with no currency
    r"\bdebited (?:by|for|with) (\d[\d,]*\.\d{1,2}|\d[\d,]{2,9})(?![-/.,]?\d|[-/]|\s*(?:days?|times)\b)", re.I)
_NOT_THE_AMOUNT = re.compile(
    r"\b(bal|balance|limit|cashback|voucher|coupon|discount|off|up ?to)\b[^.;]{0,18}$", re.I)

_DATES = [
    (re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"), "ymd"),
    (re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})\b"), "dmy"),
    (re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?[-\s]*{_MON}(?:[-\s,]*(\d{{4}}|\d{{2}})(?![\d:]))?", re.I), "dMy"),
    (re.compile(rf"\b{_MON}\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s*(\d{{4}}))?", re.I), "Mdy"),
]
_DUE_BEFORE = re.compile(r"\b(by|before|latest|on or before|till|until)\s*$", re.I)

_REFERENCE = re.compile(
    r"\b(?:upi\s*ref(?:no)?|utr|rrn|ref(?:erence|no)?|txn|transaction|order)\b"
    r"[\s.:#-]*(?:no|number|id)?[\s.:#-]*(?:is\s+)?([A-Z0-9][A-Z0-9-]{5,})", re.I)
_PROMISE = re.compile(
    r"(\d{1,2})(?:\s*(?:-|–|to)\s*(\d{1,2}))?\s*(working|business|bank|banking)?\s*(days?|din|hours?|hrs|ghante)\b", re.I)

SHOPS = ("amazon|flipkart|myntra|meesho|ajio|nykaa|swiggy|zomato|zepto|blinkit|bigbasket|jiomart|"
         "tata cliq|snapdeal|croma|firstcry|lenskart|bookmyshow|makemytrip|irctc|redbus|uber|ola|"
         "rapido|dmart|reliance digital|decathlon|pepperfry|instamart")
SHOP = re.compile(rf"\b({SHOPS})\b", re.I)

UPI = re.compile(r"\b(upi|gpay|google pay|phonepe|phone pe|paytm|bhim|vpa)\b|\bqr\b|\bscan(?:ned)?\b|"
    r"\b[\w.]{1,64}@[a-z]{2,20}\b(?!\.)", re.I)
_TRANSFER = re.compile(r"\btransfer(?:red)?\b", re.I)
_OTHER_RAIL = re.compile(r"\b(neft|rtgs|imps|atm|credit card|debit card|cheque|net ?banking)\b", re.I)
FAILED = re.compile(
    r"\bfail(?:ed|ure|s)?\b|unsuccessful|\bin ?complete\b|\b(?:is|still|under) process(?:ing)?\b|"
    r"\b(?:could|can|was|is)\s?(?:not|n'?t)\s+(?:be\s+)?(?:completed?|processed|confirm(?:ed)?|gone|go)\b|"
    r"\b(?:never|didn'?t|did not)\s+(?:arrive|land|come|show up|turn up|clear)(?:ed)?\b|"
    r"\bnothing\s+(?:has\s+)?(?:arrived|came|come|reached|received)\b|"
    r"\b(?:is|was|still|went) (?:missing|nowhere|unpaid)\b|\batak\s?gay[aei]\b|\bphas\s?gay[aei]\b|"
    r"\bcould not be\b|\b(?:not|never)\s+(?:been\s+)?(?:showing|confirmed|placed|successful|shown)\b|\bno record\b|\bn['’]t shown?\b|"
    r"\b(?:has|have|got|gets?|received|shows?|sees?)\s+(?:nothing|no (?:message|sms|record|money|payment|entry))\b|\bstatus (?:is )?unknown\b|"
    r"\b(?:show(?:s|ing)?|says?|saying)\s+(?:still )?(?:processing|pending|failed|error)\b|"
    r"\bdeclined\b|\btimed? ?out\b|\bstuck\b|\bpending\b|"
    r"\b(?:not|never|didn'?t|did not|hasn'?t|has not|wasn'?t)\s+(?:been\s+|yet\s+)?"
    r"(?:credited|received?|get|got|reach(?:ed)?|gone|go|completed?|processed|confirm(?:ed)?)|"
    r"\bnahi+n?\s+(?:mil[aei]|a+y[aei]|gay[aei]|pahun?ch[aei]|hu[aei])", re.I)
DEBITED = re.compile(
    r"\b(debited|deducted|cut|sent|paid|debit|transferred|gone|charged|taken|took)\b|"
    r"\bbalance (?:went down|dropped|(?:is |was |got )?(?:reduced|less|lower|short))\b|\b(?:left|gone from|out of) my (?:account|bank)\b|\bbalance kam\b|"
    r""
    r"\bkat\s?(?:gay?[aei]|gaye|liya|liye|chuk[aei]|raha)\b|\b(?:bhej[aei]|gay[aei]|diy[aei]|chal[aei] gay[aei])\b", re.I)
_NO_DEBIT = re.compile(
    r"\b(?:no (?:amount|money)|(?:amount|money|account)[^.]{0,20}\bnot)\b[^.]{0,25}\b(?:debited|deducted|charged)"
    r"|\bnot (?:been )?(?:debited|deducted|charged)", re.I)
_FUTURE = re.compile(
    r"\b(will|shall|to be|should|expected|initiated|within|would|soon|may take|takes?|processing)\b", re.I)
_BACK = re.compile(
    r"\b(?:refund|reversal|reversed|refunded|returned)\b[^.]{0,60}\b(?:credited|received|successful|completed)\b|"
    r"\bcredited\b.{0,80}\b(?:refund|reversal|reversed|rev)\b|\b(?:returned|reversed) to your (?:bank |a/?c |account)|\bcredited\b.{0,60}\b(?:towards|for) (?:your )?refund\b|\bupi/rev/|"
    r"\b(?:has|have) been (?:reversed|refunded)\b|"
    r"\b(?:is|was|been) reversed\b|\bgot (?:my|the) (?:refund|money back)\b|(?<!be )(?<!be re)\brefunded to your\b|\bbeen credited back\b", re.I)
_CAME_BACK = re.compile(r"\bgot (?:it|the money|my money|money|the amount) back\b|\bmoney (?:came|has come|is) back\b|"
                        r"\brefunded (?:rs\.?|₹|inr)\s*[\d,.]+ on\b", re.I)
_NOT_BACK = re.compile(r"(?:\b(?:not|never|nahi+n?)\b|n['’]t\b)[^.]{0,20}\b(?:credited|received|refunded|reversed|returned|mil[ae]|got|get|gotten|come|came)\b", re.I)
# "It failed and the amount will be refunded" only makes sense if money was taken
_WILL_RETURN = re.compile(r"\b(?:amount|money|it)\b[^.]{0,20}\b(?:will|shall)\b[^.]{0,15}\b(?:refund|revers|return|credit)\w*\b", re.I)
_REFUND_OF = re.compile(rf"\brefund(?:ed)?\b(?:(?!\d|₹|\brs\b)[^.;:\n]){{0,30}}(?:of\s+)?{_AMOUNT.pattern}", re.I)
_ATM = re.compile(r"\batm\b|\bcash machine\b", re.I)
_NO_CASH = re.compile(r"\bcash\b[^.]{0,20}\b(?:not|never|didn'?t|nahi+n?)\b|\b(?:no|not|without|didn'?t|never)\b[^.]{0,25}\bcash\b|"
                      r"\bnot dispensed\b|\b(?:cash|paise|paisa)\b[^.]{0,15}\bnahi+n?\b", re.I)
_WALLET = re.compile(r"\bwallet\b", re.I)
_REAL_UPI = re.compile(r"\b(?:upi|vpa|qr)\b", re.I)
_IMPS = re.compile(r"\bimps\b", re.I)
_TIP = re.compile(r"\b(?:if|when|whenever|agar|may|might)\b[^.]{0,25}\b(?:payment|transaction|transfer|upi|recharge|order|fail)\b", re.I)
_REFUND = re.compile(
    r"\b(?:money|amount|\d)\b[^.]{0,20}\b(?:will|shall) be (?:returned|sent back)\b|\breturned to (?:the )?source\b|"
    r"\bpromised to return\b|\brefund(?:ed|s|ing)?\b|\bmoney back\b|\bback (?:in|to|into) your (?:bank |upi )?(?:account|wallet|card)\b|"
    r"\b(?:receive|get)\b.{0,25}\bback\b|\bwapas\b.{0,30}\b(?:aa|mil|kar)", re.I)
_SHOPPING = re.compile(
    r"\b(order|return(?:ed)?|cancel(?:led|lation|ed)?|item|product|seller|booking|ticket|delivery|shop|store|subscription|course|membership|hotel|trip|plan)\b", re.I)
_TO_SHOP = re.compile(
    r"\b(merchant|shop|store|restaurant|cafe|canteen|petrol|pump|medical|pharmacy|kirana|recharge|bill|order|"
    r"mart|traders|enterprises|supermarket|hotel|checkout|dukaan|dukan|grocer(?:y|ies)|cylinder|gas|booking|fees?|portal|college|school|exam|cashier|electricity|broadband|ticket|"
    r"cab|auto|clinic|doctor|salon|gym|shopkeeper|dukandar|wal[ae] ko)\b", re.I)
_TO_PERSON = re.compile(
    r"\b(friend|brother|sister|mother|father|mom|mum|dad|landlord|roommate|flatmate|behen|mr|mrs|cousin|uncle|aunty|bhai|"
    r"bhaiya|didi|mummy|papa|maa|wife|husband|son|daughter|colleague|teacher|maid|tenant|"
    r"(?:he|she) (?:says?|said|hasn'?t|did|didn'?t|never|checked|got)|usko|unko|use nahi|"
    r"beneficiary|payee|receiver|recipient)\b", re.I)
_PROMO = re.compile(r"\b(offer|sale|win|flat|upto|up to|coupon|use code|buy now|shop now|prices? start\w*|subscribe|loan|apply now|pre-?approved)\b", re.I)

_NAME = r"((?<![A-Za-z])[A-Z][A-Za-z0-9&'.]{0,30}(?:\s+[A-Z][A-Za-z0-9&']{0,30}){0,3})(?![/\w])"
_NAME_ENDS = re.compile(r"\s+(?:ref(?:no|erence)?|utr|rrn|upi|via|on|has|is|was|not|info|avl|bal|status|date|txn|transaction|failed|using|by|and|for)\b.*$|"
                        r"(?<=[a-z]{3})\.\s.*$|(?<=[A-Z]{4})\.\s.*$", re.I | re.S)
_PARTY = [
    re.compile(r"\bto\s+([\u0900-\u0963]+(?:\s+[\u0900-\u0963]+)?)(?=\s)"),  # a name in Hindi script, after haq.hindi
    re.compile(r"\b(?:to|vpa|at)\s+(?:vpa\s+)?([\w.-]{1,64}@[a-z]{2,20})\b", re.I),
    re.compile(rf"\b(?:[Tt]o|TO|[Tt]owards|TOWARDS)\s+(?:my\s+\w+\s+|M/s\.?\s+)?{_NAME}"),
    re.compile(rf"{_NAME} (?:is |was |has )?(?:not|never) (?:been |yet )?(?:credited|received|paid)"),
    re.compile(rf"\b(?:[Aa]t|[Ff]rom|[Bb]y)\s+{_NAME}"),
    re.compile(r"\b(?:to|at)\s+((?:my|the)\s+\w+(?:\s+(?:pump|store|shop|stall|office|counter)\b)?)", re.I),
]
_NOT_A_NAME = re.compile(
    r"^(upi|a/?c|ac|x{2,}\w*|account|bank|your|rs|inr|the bank|vpa|imps|neft|ref|the account|sbi|hdfc|icici|axis|kotak|pnb|"
    r"my account|my bank|the beneficiary|the merchant|source|original|" + "|".join(_MONTHS) + r")\b", re.I)


_LESS_LIKELY = re.compile(r"\b(charge|charges|fee|worth|order value|total|mrp|original)\b[^.;]{0,18}$", re.I)


def amounts(text: str) -> list[int]:
    """Amounts in paise, best candidate first. Balances, fees and offers are left out."""
    found, weak = [], []
    for m in _AMOUNT.finditer(text):
        if _NOT_THE_AMOUNT.search(text[max(0, m.start() - 30):m.start()]):
            continue
        value = (m.group(1) or m.group(3) or m.group(5) or m.group(6)).replace(",", "").rstrip(".")
        paise = round(float(value) * 100 * _BIG.get((m.group(2) or m.group(4) or "").lower(), 1))
        if 0 < paise <= MAX_PAISE:
            # "Exam fee Rs 1,450" is the amount when nothing better is there
            (weak if _LESS_LIKELY.search(text[max(0, m.start() - 30):m.start()]) else found).append(paise)
    return found or weak


def dates(text: str, received: date) -> list[tuple[date, bool]]:
    """Dates written in the text, in order, as (date, is_a_due_date)."""
    hits: list[tuple[int, int, date, bool]] = []
    for pattern, order in _DATES:
        for m in pattern.finditer(text):
            if any(m.start() < e and s < m.end() for s, e, _, _ in hits):
                continue
            g = m.groups()
            try:
                if order == "ymd":
                    y, mo, d = int(g[0]), int(g[1]), int(g[2])
                elif order == "dmy":
                    d, mo, y = int(g[0]), int(g[1]), int(g[2])
                elif order == "dMy":
                    d, mo, y = int(g[0]), _MONTHS[g[1].lower()[:3]], int(g[2] or 0)
                else:
                    d, mo, y = int(g[1]), _MONTHS[g[0].lower()[:3]], int(g[2] or 0)
                due = bool(_DUE_BEFORE.search(text[max(0, m.start() - 15):m.start()]))
                if y == 0:
                    value = date(received.year, mo, d)
                    if due and value < received - timedelta(days=180):
                        value = date(received.year + 1, mo, d)
                    elif not due and value > received + timedelta(days=1):
                        value = date(received.year - 1, mo, d)
                else:
                    value = date(y + 2000 if y < 100 else y, mo, d)
            except ValueError:
                continue
            hits.append((m.start(), m.end(), value, due))
    # Hindi "kal" means both yesterday and tomorrow, so it needs a past-tense verb nearby.
    past = r"yesterday|kal(?=[^.]{0,60}\b(?:tha|thi|the|kiya|kiye|bheja|bheje|kat)\b)|\bthe kal\b"
    for word, back in ((past, 1), (r"today|aaj", 0)):
        if m := re.search(rf"\b(?:{word})\b", text, re.I):
            hits.append((m.start(), m.end(), received - timedelta(days=back), False))
    return [(d, due) for _, _, d, due in sorted(hits)]


def promise(text: str) -> tuple[int, bool] | None:
    """The longest wait the message promises, as (days, are_working_days)."""
    if m := re.search(r"\bT\s?\+\s?(\d{1,2})\b\s*(working|business|bank)?", text):
        return int(m.group(1)), bool(m.group(2))
    for m in _PROMISE.finditer(text):
        before = text[max(0, m.start() - 60):m.start()]
        if re.search(r"\b(within|in|takes?|expected|next|wait|up ?to)\b", before, re.I) or re.match(
                r"\s*(me|mein|mai)\b", text[m.end():], re.I) or m.group(3):
            n = int(m.group(2) or m.group(1))
            if m.group(4).lower().startswith(("h", "g")):
                n = max(1, -(-n // 24))
            return n, bool(m.group(3))
    return None


def reference(text: str) -> str | None:
    for m in _REFERENCE.finditer(text):
        if sum(c.isdigit() for c in m.group(1)) >= 4:
            return m.group(1).strip("-")
    return None


def references(text: str) -> list[str]:
    """Every reference in the text, including a list such as "Ref 111 and 222"."""
    found = [m.group(1).strip("-") for m in _REFERENCE.finditer(text) if sum(c.isdigit() for c in m.group(1)) >= 4]
    found += re.findall(r"\b\d{10,14}\b", text) if found else []
    return list(dict.fromkeys(found))


def party(text: str) -> str | None:
    if m := SHOP.search(text):
        return m.group(1)
    for pattern in _PARTY:
        for m in pattern.finditer(text):
            name = m.group(1)
            name = (name if "@" in name else _NAME_ENDS.sub("", name)).strip(" .")
            if len(name) > 1 and not _NOT_A_NAME.match(name):
                return name
    return None


_FOOTER = re.compile(
    r"\b(?:to|for|report)\s+(?:any\s+)?dispute\b(?:[^.\n]|\.(?=\S))*|\bdispute\s*-?\s*call\b(?:[^.\n]|\.(?=\S))*|\bcall\s+[\d -]{6,}\s*(?:for|to)\s+(?:any\s+)?(?:dispute|report)(?:[^.\n]|\.(?=\S))*|"
    r"\b(?:trxn\.? |txn\.? )?not\s+(?:you|u|done by you|by you)\s*\?(?:[^.\n]|\.(?=\S))*|\bblock\s+(?:a/?c|card|upi)\s*\?(?:[^.\n]|\.(?=\S))*|\bsms\s+(?:block|blk)\b(?:[^.\n]|\.(?=\S))*|"
    r"\bif\s+(?:not|this was not|txn not)\b[^.\n]*(?:\.|$)|\bcall\s+\d[\d -]{5,}\s*if\b(?:[^.\n]|\.(?=\S))*|\bsmall txns\?(?:[^.\n]|\.(?=\S))*", re.I)


_OWN_WORDS = re.compile(r"\b(?:but|however|the payment|my payment|this payment|it (?:has |is |was )?(?:failed|not|stuck)|failed|money|paise|par|lekin)\b", re.I)


def body(text: str) -> str:
    """The message without the help line banks add to every alert, such as "Not you? Call 1800..."."""
    def own_words(m: re.Match) -> str:  # a complaint typed straight after the help line is kept
        start = _OWN_WORDS.search(m.group(0))
        return " . " + m.group(0)[start.start():] if start else " "

    return _FOOTER.sub(own_words, text)


def kind_of(text: str) -> Kind:
    text = body(text)
    text = re.sub(r"(?<=\d)\.(?=\d)", "", text)  # so a decimal point is not taken for the end of a sentence
    failed = bool(FAILED.search(text))
    upi = bool(UPI.search(text) or (_TRANSFER.search(text) and not _OTHER_RAIL.search(text)))
    if _NO_DEBIT.search(text):
        return Kind.NOT_A_CLAIM
    if FAILED.search(text) and _CAME_BACK.search(text) and not _NOT_BACK.search(text):
        return Kind.MONEY_BACK
    if _BACK.search(text) and not _FUTURE.search(text) and not _NOT_BACK.search(text):
        return Kind.MONEY_BACK
    if FAILED.search(text) or _NO_CASH.search(text):
        if _ATM.search(text) and _NO_CASH.search(text) and DEBITED.search(text):
            return Kind.ATM_CASH
        if _IMPS.search(text) and FAILED.search(text) and DEBITED.search(text):
            return Kind.IMPS_TRANSFER
        if _WALLET.search(text) and not _REAL_UPI.search(text) and DEBITED.search(text) and not _REFUND.search(text):
            return Kind.WALLET_PAYMENT
    shop = bool(SHOP.search(text))
    if _REFUND.search(text) and (shop or _SHOPPING.search(text)) and not (upi and failed) and (
            shop or amounts(text) or reference(text)):
        return Kind.NOT_A_CLAIM if _PROMO.search(text) and not reference(text) else Kind.SHOPPING_REFUND
    if upi and failed and (DEBITED.search(text) or (_WILL_RETURN.search(text) and amounts(text) and not re.search(r"\bif\b[^.]{0,20}\bfails\b", text, re.I))):
        return payment_kind(text)
    return Kind.NOT_A_CLAIM


def payment_kind(text: str) -> Kind:
    """Person or shop, for a payment already known to have failed."""
    if SHOP.search(text) or _TO_SHOP.search(text):
        return Kind.UPI_MERCHANT
    who = party(text)
    if _TO_PERSON.search(text) or (who and "@" not in who):
        return Kind.UPI_TRANSFER
    return Kind.UPI_UNKNOWN


def no_loss(text: str) -> bool:
    """The message itself says nothing was taken, or it is an offer or a general tip."""
    return bool(_NO_DEBIT.search(text) or _PROMO.search(text) or _TIP.search(text) or _BACK.search(text))


def failed_without_debit(text: str) -> bool:
    """A UPI payment failed, and the message does not say if money was taken."""
    return bool(UPI.search(text) and FAILED.search(text) and amounts(text) and not DEBITED.search(text)
                and not _NO_DEBIT.search(text) and not _REFUND.search(text) and not _BACK.search(text)
                and not _PROMO.search(text) and not _TIP.search(text))


def unusable_date(text: str, received: date) -> bool:
    """A date is written, but it can't be the day of the payment: 31-11, 12/24 or a year still to come."""
    return bool(re.search(r"\b\d{1,2}[-/.]\d{1,2}[-/.](?:\d{4}|\d{2})\b", text)) and not any(
        due for _, due in dates(text, received))


def _the_day(kind: Kind, days: list[date]) -> date | None:
    """The day of the payment, or for money that came back, the last day named: when it arrived."""
    return (max(days) if kind is Kind.MONEY_BACK else days[0]) if days else None


def tidy(text: str) -> str:
    """Undo copy-paste damage: odd spaces, invisible characters and full-width digits."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf" or ch == "\u200d")
    return re.sub(r"[^\S\n]+", " ", text).strip()


def read(text: str, received: date, kind: Kind | None = None) -> Reading:
    kind = kind or kind_of(text)
    if kind is Kind.NOT_A_CLAIM:
        return Reading(kind=kind)
    money, when = amounts(text), dates(text, received)
    if kind in (Kind.SHOPPING_REFUND, Kind.MONEY_BACK) and (m := _REFUND_OF.search(text)) and (near := amounts(m.group(0))):
        money = near
    r = Reading(
        kind=kind,
        amount_paise=money[0] if money else None,
        event_date=_the_day(kind, [d for d, due in when if not due and d <= received + timedelta(days=1)]),
        party=None if kind is Kind.ATM_CASH else party(text),
        reference=reference(text),
    )
    if kind is Kind.SHOPPING_REFUND:
        r.promised_by = next((d for d, due in when if due), None)
        if not r.promised_by and (p := promise(text)):
            r.promised_days, r.promised_working_days = p
    return r


class BuiltInReader:
    name = "built-in reader"

    def read(self, text: str, received: date) -> Reading:
        return read(text, received)
