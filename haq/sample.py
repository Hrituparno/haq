"""Made-up history for trying the Insights screen. Every message goes through the real agent on its own date."""

from datetime import UTC, date, datetime, time, timedelta

from . import cases
from .agent import Agent, State
from .db import Case, Run

# days ago, message ({d} is the date), then what the user did: (action, days after the payment)
HISTORY = [
    (171, "Rs 1,200 debited on {d} to Kiran Joshi via UPI but failed. Ref 700000000001", [("refunded", 1)]),
    (163, "Flipkart: refund of Rs 899 for order 70000002 initiated on {d}. It will reach you in 5 days.", [("refunded", 4)]),
    (149, "Rs 3,500 debited on {d} to Meera Shah via UPI but failed. Ref 700000000003",
     [("complained", 9), ("refunded", 12), ("compensated", 30)]),
    (138, "Ajio: refund of Rs 2,199 for order 70000004 initiated on {d}. It will reach you in 7 days.",
     [("complained", 15), ("refunded", 24)]),
    (121, "UPI payment of Rs 640 at Sharma Medical Store failed on {d}. Amount debited. Ref 700000000005", [("refunded", 5)]),
    (112, "Your refund is ready. Enter your UPI PIN to receive Rs 2,500.", []),
    (104, "Amazon: refund of Rs 1,349 for order 70000006 initiated on {d}. It will reach you in 5 days.", [("refunded", 3)]),
    (93, "Rs 5,000 debited on {d} to Arjun Nair via UPI but failed. Ref 700000000007", [("complained", 6), ("refunded", 8)]),
    (81, "Ajio: refund of Rs 1,650 for order 70000008 initiated on {d}. It will reach you in 7 days.",
     [("complained", 14), ("refunded", 19)]),
    (74, "Rs 430 debited to Hotel Sagar via UPI on {d}. Ref 700000000090. Thank you.", []),
    (66, "UPI payment of Rs 2,250 at Croma store failed on {d}. Amount debited. Ref 700000000009",
     [("complained", 11), ("refunded", 13)]),
    (58, "Flipkart: refund of Rs 3,299 for order 70000010 initiated on {d}. It will reach you in 5 days.", [("refunded", 6)]),
    (47, "Refund pending! Click http://refund-now.xyz and verify your account to claim Rs 4,000", []),
    (41, "Rs 1,800 debited on {d} to Pooja Rao via UPI but failed. Ref 700000000011", [("complained", 5)]),
    (33, "Myntra: refund of Rs 1,120 for order 70000012 initiated on {d}. It will reach you in 7 days.", [("refunded", 7)]),
    (24, "Ajio: refund of Rs 2,799 for order 70000013 initiated on {d}. It will reach you in 7 days.", [("complained", 13)]),
    (12, "UPI payment of Rs 960 at Green Mart failed on {d}. Amount debited. Ref 700000000014", []),
    (9, "Rs 420 debited via UPI but transaction failed on {d}. Ref 700000000015", []),
    (4, "Rs 2,000 debited on {d} to Rahul Sharma via UPI but failed. Ref 700000000016", []),
    (2, "Amazon: refund of Rs 749 for order 70000017 initiated on {d}. It will reach you in 5 days.", []),
]


def load(workspace: str, today: date) -> list[Case | Run]:
    agent, rows = Agent(), []
    for ago, text, actions in HISTORY:
        day = today - timedelta(days=ago)
        s = agent.run(State(text=text.format(d=f"{day:%d-%m-%Y}"), received=day, today=day))
        rows.append(record(workspace, s, 2, sample=True))
        if s.outcome not in ("case", "needs_info"):
            continue
        c = cases.open_case(workspace, s)
        c.sample, c.created_at = True, datetime.combine(day, time(12), UTC)
        for what, after in actions:
            on = day + timedelta(days=after)
            cases.refresh(c, on)
            cases.mark(c, what, on, on)
        rows.append(c)
    return rows


def record(workspace: str, s: State, millis: int, sample: bool = False) -> Run:
    """What happened, without the message."""
    used = {t.tool for t in s.trace}
    return Run(workspace=workspace, on=s.today, outcome=s.outcome or "not_a_claim", millis=millis, asked=bool(s.question),
               reader=s.readers_used[0] if s.readers_used else None, dropped="check_facts" in used, blocked="guard" in used,
               sample=sample)
