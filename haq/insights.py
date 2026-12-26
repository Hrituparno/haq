"""Numbers for the Insights screen, worked out from cases and runs. Nothing here is stored."""

from collections import defaultdict
from datetime import date
from statistics import mean, median

from . import cases, rules
from .cases import Status
from .db import Case, Run
from .models import Kind, rupees

STAGES = [("waiting", "Waiting, still on time"), ("late", "Late, no complaint yet"), ("chasing", "Complaint in progress"),
          ("answer", "Needs an answer from you")]
_STAGE = {Status.WAITING: "waiting", Status.OVERDUE: "late", Status.NO_DATE: "late", Status.COMPLAINED: "chasing",
          Status.ESCALATE: "chasing", Status.ESCALATED: "chasing", Status.NEEDS_INFO: "answer"}
OUTCOMES = [("case", "Opened a case"), ("needs_info", "Opened a case and asked you"),
            ("money_back", "Spotted money coming back"), ("help", "Explained what to do instead"),
            ("not_a_claim", "Found nothing owed"), ("scam", "Stopped a scam")]


def window(today: date, months: int) -> list[date]:
    """First day of each of the last `months` months, oldest first."""
    n = today.year * 12 + today.month - 1
    return [date(i // 12, i % 12 + 1, 1) for i in range(n - months + 1, n + 1)]


def _group(c: Case) -> str | None:
    if c.kind == Kind.SHOPPING_REFUND:
        return c.party or "Other shops"
    return {Kind.UPI_TRANSFER: "UPI to people", Kind.UPI_MERCHANT: "UPI to shops", Kind.IMPS_TRANSFER: "IMPS transfers",
            Kind.ATM_CASH: "ATMs", Kind.WALLET_PAYMENT: "Wallets"}.get(Kind(c.kind))


def _late(c: Case, today: date) -> int:
    return rules.days_late(c.due, min(c.refunded_on or today, today))


def _days(n: float) -> str:
    n = round(n)
    return f"{n} day{'' if n == 1 else 's'}"


def build(all_cases: list[Case], all_runs: list[Run], today: date, months: int) -> dict:
    starts = window(today, months)
    mine = [c for c in all_cases if starts[0] <= c.event_date <= today and c.amount_paise and not c.reached_on and not c.unconfirmed]
    runs = [r for r in all_runs if starts[0] <= r.on <= today]
    back = [c for c in mine if c.refunded_on]
    out = [c for c in mine if not c.refunded_on]

    by_month = {s: {"month": s, "back": 0, "out": 0} for s in starts}
    for c in mine:
        row = by_month[c.event_date.replace(day=1)]
        row["back"] += cases.returned(c)
        row["out"] += cases.outstanding(c)

    stage_of: dict[str, list[Case]] = defaultdict(list)
    for c in out:
        stage_of[_STAGE[cases.status(c, today)]].append(c)

    groups: dict[str, list[Case]] = defaultdict(list)
    for c in mine:
        if c.due and (g := _group(c)):
            groups[g].append(c)
    waits = sorted(({"name": g, "cases": len(cs), "late": round(mean(_late(c, today) for c in cs), 1),
                     "open": sum(not c.refunded_on for c in cs)} for g, cs in groups.items()),
                   key=lambda w: (-w["late"], w["name"]))[:6]

    possible = [c for c in mine if cases.owed(c, today) and not c.compensated_on and not c.dropped_on]
    received = sum(cases.owed(c, today) for c in mine if c.compensated_on)
    dated = [c for c in back if c.due]
    on_time = sum(not _late(c, today) for c in dated)

    return {
        "months": months, "cases": len(mine), "has_sample": any(c.sample for c in all_cases) or any(r.sample for r in all_runs),
        "back": sum(cases.returned(c) for c in mine), "out": sum(cases.outstanding(c) for c in out),
        "back_count": len(back), "out_count": len(out),
        "days_to_return": round(mean((c.refunded_on - c.event_date).days for c in back), 1) if back else None,
        "on_time": on_time, "on_time_of": len(dated),
        "compensation_possible": sum(cases.owed(c, today) for c in possible), "compensation_received": received,
        "by_month": list(by_month.values()),
        "stages": [{"key": k, "name": n, "cases": len(stage_of[k]), "amount": sum(cases.outstanding(c) for c in stage_of[k])}
                   for k, n in STAGES if stage_of[k]],
        "waits": waits, "notes": _notes(mine, waits, possible, today),
        "agent": _agent(runs),
    }


def _notes(mine: list[Case], waits: list[dict], possible: list[Case], today: date) -> list[str]:
    """Plain statements the user can act on. Each one appears only when the data supports it."""
    notes = []
    if possible:
        total = sum(cases.owed(c, today) for c in possible)
        n = len(possible)
        notes.append(f"Up to {rupees(total)} in compensation may be unclaimed on {n} late payment{'' if n == 1 else 's'}.")
    if len(waits) > 1 and waits[0]["late"] >= 1:
        w = waits[0]
        notes.append(f"{w['name']} kept you waiting longest: {_days(w['late'])} late"
                     + (f" on average over {w['cases']} cases." if w["cases"] > 1 else " in 1 case."))
    gaps = [(c.complained_on - c.due).days for c in mine if c.complained_on and c.due and c.complained_on > c.due]
    if len(gaps) > 1 and median(gaps) > 1:
        notes.append(f"You usually complain {_days(median(gaps))} after the deadline. You can do it the very next day.")
    return notes


def _agent(runs: list[Run]) -> dict:
    count = defaultdict(int)
    for r in runs:
        count[r.outcome] += 1
    return {
        "messages": len(runs), "outcomes": [{"key": k, "name": n, "count": count[k]} for k, n in OUTCOMES if count[k]],
        "dropped": sum(r.dropped for r in runs), "blocked": sum(r.blocked for r in runs),
        "millis": round(median(r.millis for r in runs)) if runs else None,
        "readers": sorted({r.reader for r in runs if r.reader}),
    }
