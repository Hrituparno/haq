"""The agent: a planner picks the next tool, a guard decides whether it may run.

The planner can be a language model or the built-in policy. Either way it only
chooses among tools whose preconditions hold, so no planner can skip the safety
check, calculate without a rule, or open a case with a missing amount.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from . import rules
from .grounding import ground
from .models import CLAIMS, Kind, Reading, Step, nice_date, rupees
from .reader import BuiltInReader
from .safety import Safety, check

MAX_STEPS = 12


class Reader(Protocol):
    name: str

    def read(self, text: str, received: date) -> Reading: ...


@dataclass
class State:
    text: str
    received: date
    today: date
    find_match: Callable[[Reading], str | None] = lambda _: None
    safety: Safety | None = None
    reading: Reading | None = None
    readers_used: list[str] = field(default_factory=list)
    date_assumed: bool = False
    rule: rules.Rule | None = None
    calculated: bool = False
    due: date | None = None
    match_id: str | None = None
    question: str | None = None
    outcome: str | None = None  # scam, not_a_claim, needs_info, case, money_back
    trace: list[Step] = field(default_factory=list)

    def note(self, tool: str, summary: str, ok: bool = True) -> None:
        self.trace.append(Step(tool=tool, summary=summary, ok=ok))


def missing(r: Reading) -> list[str]:
    """Facts that would change the answer, in the order to ask for them."""
    gaps = []
    if r.kind is Kind.UPI_UNKNOWN:
        gaps.append("payee")
    if r.amount_paise is None:
        gaps.append("amount")
    if r.kind is Kind.SHOPPING_REFUND and r.promised_days is None and r.promised_by is None:
        gaps.append("promise")
    return gaps


def too_old(r: Reading) -> bool:
    return bool(r.event_date and r.event_date < rules.RULE_START)


class Agent:
    def __init__(self, reader: Reader | None = None, planner: "Planner | None" = None):
        self.backup = BuiltInReader()
        self.reader = reader or self.backup
        self.policy = Policy()
        self.planner = planner or self.policy
        self.tools: dict[str, Callable[[State], None]] = {
            "check_safety": self._check_safety,
            "read_message": self._read,
            "read_again": self._read_again,
            "ask_user": self._ask,
            "find_rule": self._find_rule,
            "calculate_deadline": self._calculate,
            "match_open_case": self._match,
            "open_case": self._open,
            "dismiss": self._dismiss,
        }

    # The guard

    def allowed(self, s: State) -> list[str]:
        if s.outcome:
            return []
        if s.safety is None:
            return ["check_safety"]
        if s.safety.scam:
            return ["dismiss"]
        if s.reading is None:
            return ["read_message"]
        second_look = ["read_again"] if self.backup.name not in s.readers_used else []
        if s.reading.kind is Kind.NOT_A_CLAIM:
            return ["dismiss", *second_look]
        if s.reading.kind is Kind.MONEY_BACK:
            return ["match_open_case", *second_look]
        if too_old(s.reading):
            return ["dismiss"]
        if missing(s.reading):
            return ["ask_user", *second_look]
        if s.rule is None:
            return ["find_rule", *second_look]
        if not s.calculated:
            return ["calculate_deadline"]
        return ["open_case"]

    def run(self, s: State) -> State:
        for _ in range(MAX_STEPS):
            options = self.allowed(s)
            if not options:
                break
            choice = self.planner.choose(s, options)
            if choice not in options:
                s.note("guard", f"Stopped an unexpected step ({str(choice)[:40]}) and used the safe one.", ok=False)
                choice = self.policy.choose(s, options)
            self.tools[choice](s)
        return s

    # The tools

    def _check_safety(self, s: State) -> None:
        s.safety = check(s.text)
        if s.safety.scam:
            s.note("check_safety", "Found signs of a scam.", ok=False)
        elif s.safety.injection:
            s.note("check_safety", "The message tries to give me instructions. I treat it as text only and keep it "
                                   "away from the language model.", ok=False)
        else:
            s.note("check_safety", "No scam signs found.")

    def _read_with(self, s: State, tool: str, reader: Reader) -> None:
        try:
            raw = reader.read(s.text, s.received)
        except Exception:  # any model or network failure falls back
            if reader is self.backup:
                raise
            s.note(tool, f"The {reader.name} did not answer, so I used the built-in reader.", ok=False)
            reader = self.backup
            raw = reader.read(s.text, s.received)
        s.readers_used.append(reader.name)
        s.reading, dropped = ground(raw, s.text, s.received)
        if dropped:
            s.note("check_facts", f"Dropped {', '.join(dropped)}: not backed by the message.", ok=False)
        s.note(tool, _describe(s.reading))

    def _read(self, s: State) -> None:
        self._read_with(s, "read_message", self.backup if s.safety and s.safety.injection else self.reader)

    def _read_again(self, s: State) -> None:
        self._read_with(s, "read_again", self.backup)

    def _ask(self, s: State) -> None:
        assert s.reading
        self._settle_date(s)
        s.question = missing(s.reading)[0]
        s.outcome = "needs_info"
        s.note("ask_user", {"payee": "I can't tell if this was paid to a person or a shop, and the deadline differs.",
                            "amount": "The message does not say how much.",
                            "promise": "The message gives no refund date."}[s.question])

    def _settle_date(self, s: State) -> None:
        assert s.reading
        if s.reading.event_date is None:
            s.reading.event_date, s.date_assumed = s.received, True

    def _find_rule(self, s: State) -> None:
        assert s.reading
        s.rule = rules.RULES[s.reading.kind]
        s.note("find_rule", f"{s.rule.title}: {s.rule.source}.")

    def _calculate(self, s: State) -> None:
        assert s.reading
        self._settle_date(s)
        s.due = rules.deadline(s.reading.kind, s.reading.event_date, s.reading)
        s.calculated = True
        late = rules.days_late(s.due, s.today)
        s.note("calculate_deadline", (f"Due by {nice_date(s.due)}" + (f", {late} days late." if late > 1 else
               ", 1 day late." if late else ", still on time.")) if s.due else "No due date to hold them to.")

    def _match(self, s: State) -> None:
        assert s.reading
        s.match_id = s.find_match(s.reading)
        s.outcome = "money_back"
        s.note("match_open_case", "This looks like the money for one of your open cases." if s.match_id
               else "Money came back, but no open case has this amount.")

    def _open(self, s: State) -> None:
        s.outcome = "case"
        s.note("open_case", "Opened a case and started watching the date.")

    def _dismiss(self, s: State) -> None:
        s.outcome = "scam" if s.safety and s.safety.scam else "not_a_claim"
        old = s.reading and s.reading.kind in CLAIMS and too_old(s.reading)
        s.note("dismiss", f"This is from before {nice_date(rules.RULE_START)}, when these rules began. No case opened."
               if old else "Stopped here. No case opened.")


class Planner(Protocol):
    def choose(self, s: State, options: list[str]) -> str: ...


class Policy:
    """The built-in planner. The guard lists the usual next step first."""

    def choose(self, s: State, options: list[str]) -> str:
        weak = s.reading and (s.reading.kind is Kind.NOT_A_CLAIM or missing(s.reading))
        return "read_again" if weak and "read_again" in options else options[0]


def _describe(r: Reading) -> str:
    label = {Kind.UPI_TRANSFER: "A failed UPI transfer to a person", Kind.UPI_MERCHANT: "A failed UPI payment to a shop",
             Kind.UPI_UNKNOWN: "A failed UPI payment", Kind.SHOPPING_REFUND: "A refund a shop has promised",
             Kind.MONEY_BACK: "Money that has come back", Kind.NOT_A_CLAIM: "Nothing here shows money owed to you"}[r.kind]
    if r.kind in CLAIMS and r.amount_paise:
        label += f", {rupees(r.amount_paise)}"
    return label + "."
