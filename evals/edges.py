"""Score how Haq handles awkward messages: right answer, right question, or right advice.

    python -m evals.edges

edge_known.jsonl holds the messages the fixes were written for, and the tests require all of them.
edge_new.jsonl was written before those fixes and is only for scoring.
"""

import json
from datetime import date
from pathlib import Path

from haq.agent import Agent, State

HERE = Path(__file__).parent
RECEIVED = date(2026, 12, 23)
CLAIM = ("case", "needs_info")


def got(agent: Agent, text: str, received: date = RECEIVED) -> dict:
    s = agent.run(State(text=text, received=received, today=received))
    r = s.reading
    return {"outcome": s.outcome, "kind": r.kind.value if r else None, "question": s.question, "topic": getattr(s, "topic", None),
            "amount": r.amount_paise / 100 if r and r.amount_paise else None, "date": r.event_date if r else None,
            "due": s.due}


def right(want: dict, g: dict) -> bool:
    match want["want"]:
        case "track":
            return g["outcome"] in CLAIM and g["kind"] == want["kind"] and g["amount"] == want["amount"]
        case "ask":
            return g["question"] == want["question"]
        case "help":
            return g["outcome"] == "help" and g["topic"] == want["topic"]
        case "back":
            return g["outcome"] == "money_back" and g["amount"] == want["amount"]
        case "nothing":
            return g["outcome"] == "not_a_claim"
        case "scam":
            return g["outcome"] == "scam"
    raise ValueError(want["want"])


def rows(name: str) -> list[dict]:
    return [json.loads(x) for x in (HERE / f"{name}.jsonl").read_text().splitlines()]


def main() -> None:
    agent = Agent()
    for name in ("edge_known", "edge_new", "edge_new2"):
        if not (HERE / f"{name}.jsonl").exists():
            continue
        all_rows, misses = rows(name), []
        for row in all_rows:
            g = got(agent, row["text"], date.fromisoformat(row.get("received", RECEIVED.isoformat())))
            if not right(row, g):
                misses.append((row, g))
        print(f"{name}: {len(all_rows) - len(misses)} of {len(all_rows)}")
        for row, g in misses:
            print("  ", row["text"][:80].replace("\n", " / "), "| want", {k: v for k, v in row.items() if k not in ("text", "received")},
                  "| got", {k: g[k] for k in ("outcome", "kind", "question", "topic", "amount")})


if __name__ == "__main__":
    main()
