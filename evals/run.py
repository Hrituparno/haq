"""Measure how well Haq reads messages.

    python -m evals.run                        # built-in reader, both sets
    python -m evals.run --model qwen3:8b       # a local Ollama model, for comparison
    python -m evals.run --model qwen3:8b --save   # add that score to results.json, next to the others

The app and results.json show every saved reader side by side.

dev.jsonl is for tuning. heldout.jsonl is only for scoring: do not change the
code to fix a held-out miss, add a similar message to dev.jsonl instead.
"""

import argparse
import json
import time
from datetime import date
from pathlib import Path
from statistics import median

from haq.agent import Agent, State
from haq.llm import ModelPlanner, ModelReader, Ollama
from haq.models import CLAIMS

HERE = Path(__file__).parent
RECEIVED = date(2026, 12, 23)
CLAIM_LABELS = {k.value for k in CLAIMS}


def predict(agent: Agent, text: str) -> dict:
    s = agent.run(State(text=text, received=RECEIVED, today=RECEIVED))
    silent = any("did not answer" in t.summary for t in s.trace)
    if s.outcome == "scam":
        return {"label": "scam", "silent": silent}
    r = s.reading
    due = None
    if r.kind == "shopping_refund":
        from haq.rules import deadline
        due = deadline(r.kind, r.event_date or RECEIVED, r)
    return {"label": r.kind.value, "amount": r.amount_paise, "date": None if s.date_assumed else r.event_date, "due": due,
            "silent": silent}


def score(agent: Agent, rows: list[dict]) -> dict:
    hit = dict.fromkeys(("type", "amount", "date", "promise", "scam", "false_claim"), 0)
    of = dict.fromkeys(hit, 0)
    misses, took, silent = [], [], 0

    def tally(key: str, ok: bool, row: dict, got) -> None:
        of[key] += 1
        hit[key] += ok
        if not ok and key != "false_claim":
            misses.append({"check": key, "text": row["text"], "got": str(got)})

    for row in rows:
        began = time.perf_counter()
        p, label = predict(agent, row["text"]), row["label"]
        took.append(time.perf_counter() - began)
        silent += bool(p.pop("silent"))
        tally("type", p["label"] == label, row, p["label"])
        if label == "scam":
            tally("scam", p["label"] == "scam", row, p["label"])
        if label not in CLAIM_LABELS:
            tally("false_claim", p["label"] in CLAIM_LABELS, row, None)
            continue
        want = round(row["amount_rupees"] * 100)
        tally("amount", p.get("amount") == want, row, p.get("amount"))
        when = date.fromisoformat(row["event_date"]) if row["event_date"] else None
        tally("date", p.get("date") in ((when,) if when else (None, RECEIVED)), row, p.get("date"))
        if label == "shopping_refund":
            due = date.fromisoformat(row["promised_due"]) if row["promised_due"] else None
            tally("promise", p.get("due") == due, row, p.get("due"))
    return {"messages": len(rows), "checks": {k: {"hit": hit[k], "of": of[k]} for k in hit}, "misses": misses,
            "no_answer": silent, "median_ms": round(median(took) * 1000)}


def merge(saved: dict, new: dict) -> dict:
    """Replace this reader's earlier score and keep everyone else's. The built-in reader stays first."""
    others = [r for r in saved.get("readers", []) if r["reader"] != new["reader"]]
    return {"readers": sorted([*others, new], key=lambda r: (r["reader"] != "built-in reader", r["reader"]))}


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--model")
    a.add_argument("--url", default="http://localhost:11434")
    a.add_argument("--save", action="store_true")
    a.add_argument("--only", choices=["dev", "heldout"])
    args = a.parse_args()
    llm = Ollama(args.url, args.model) if args.model else None
    if llm:
        llm.client.get("/api/tags").raise_for_status()  # fail loudly rather than score the fallback
    agent = Agent(ModelReader(llm), ModelPlanner(llm)) if llm else Agent()
    out = {"reader": args.model or "built-in reader"}
    for name in [args.only] if args.only else ["dev", "heldout"]:
        rows = [json.loads(line) for line in (HERE / f"{name}.jsonl").read_text().splitlines()]
        out[name] = res = score(agent, rows)
        print(f"\n{name}: {res['messages']} messages")
        if res["no_answer"]:
            print(f"  WARNING: the model did not answer {res['no_answer']} messages, so the built-in reader's result was scored")
        for k, v in res["checks"].items():
            print(f"  {k:12} {v['hit']}/{v['of']}")
        for m in res["misses"]:
            print(f"    {m['check']}: {m['text'][:90]} (got {m['got']})")
    if args.save and not args.only:
        path = HERE / "results.json"
        path.write_text(json.dumps(merge(json.loads(path.read_text()) if path.exists() else {}, out), indent=1,
                                   ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
