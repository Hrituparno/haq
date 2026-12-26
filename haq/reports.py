"""Messages Haq got wrong. Names and numbers are removed before the user sees the copy they may send.

    python -m haq.reports      # print what has been sent, newest first
"""

import re

from .words import WORDS

_LINK = re.compile(r"\b(?:https?://|www\.)\S+", re.I)
_ID = re.compile(r"\b[\w.+-]+@[\w.-]+")
_WORD = re.compile(r"\[\w+\]|[^\W_][\w'’\u0900-\u097f]*")


def _mask(m: re.Match) -> str:
    word = m.group(0)
    if word.startswith("["):  # already taken out
        return word
    letters = re.sub(r"\d", "", word).lower().replace("’", "'")
    if letters in WORDS or not letters or (len(letters) <= 2 and letters.isascii()):
        return word
    return "[code]" if letters != word.lower().replace("’", "'") else "[word]"


def clean(text: str) -> str:
    """Take out links, IDs, digits and every word that isn't a common one, in any script or spelling."""
    text = _WORD.sub(_mask, _ID.sub("[id]", _LINK.sub("[link]", text)))
    return re.sub(r"\d", "9", re.sub(r"\[word\](?:\s*\[word\])+", "[word]", text)).strip()


def main() -> None:
    import os

    from .db import Report, make_sessions
    with make_sessions(os.getenv("DATABASE_URL", "sqlite:///haq.db"))() as db:
        for r in db.query(Report).order_by(Report.id.desc()):
            print(f"{r.on}  {r.outcome} / {r.problem}\n    {r.text}\n")


if __name__ == "__main__":
    main()
