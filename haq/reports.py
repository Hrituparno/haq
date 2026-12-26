"""Messages Haq got wrong. Names and numbers are removed before the user sees the copy they may send.

    python -m haq.reports      # print what has been sent, newest first
"""

import re

from . import reader

_LINK = re.compile(r"\b(?:https?://|www\.)\S+", re.I)
_ID = re.compile(r"\b[\w.+-]+@[\w.-]+")
_CAPITAL = re.compile(r"\b[A-Z][A-Za-z']+\b")
_KEEP = set("""upi imps neft rtgs atm sms otp pin utr rrn ref txn rs inr ac avl bal info dear customer your you my me we the a an i to
on by at in of for from is it if not no and but or has have was were been be with this that then paid sent refund refunded amount money
payment transaction transfer failed failure pending declined successful unsuccessful debited credited deducted reversed account bank
wallet card credit debit order item return returned cancelled delivery booking ticket pnr call alert update thank thanks please balance
yesterday today date status order customer hi hello sir madam jan feb mar apr may jun jul aug sep sept oct nov dec january february march
april june july august september october november december mon tue wed thu fri sat sun india sbi hdfc icici axis kotak pnb canara idfc
yes union bob boi federal indusind gpay phonepe paytm bhim google pay amazon flipkart myntra meesho ajio nykaa swiggy zomato zepto
blinkit bigbasket jiomart croma irctc uber ola netflix fastag mobikwik autopay toll plaza""".split())


def clean(text: str) -> str:
    """Take out links, IDs, digits and anything that looks like a name."""
    text = _ID.sub("[id]", _LINK.sub("[link]", text))
    if who := reader.party(text):
        if who.lower() not in _KEEP and not reader.SHOP.fullmatch(who):
            text = re.sub(re.escape(who), "[name]", text, flags=re.I)
    text = _CAPITAL.sub(lambda m: m.group(0) if m.group(0).lower() in _KEEP or m.group(0) == "Name" else "[name]", text)
    return re.sub(r"\d", "9", re.sub(r"(?:\[name\]\s*){2,}", "[name] ", text)).strip()


def main() -> None:
    import os

    from .db import Report, make_sessions
    with make_sessions(os.getenv("DATABASE_URL", "sqlite:///haq.db"))() as db:
        for r in db.query(Report).order_by(Report.id.desc()):
            print(f"{r.on}  {r.outcome} / {r.problem}\n    {r.text}\n")


if __name__ == "__main__":
    main()
