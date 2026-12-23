# Haq (हक़)

An AI agent that catches money you are owed and forgot to chase.

A UPI payment fails after your account is debited. A shop says "refund in 5-7 days" and goes quiet. Paste the message, and Haq works out who owes you, finds the official rule, watches the deadline and prepares the complaint. You check it and send it.

![Haq on a phone: home, a late payment, and a blocked scam](docs/images/app.png)

## How it works

```
message -> safety check -> read -> check facts against the message -> find rule -> calculate -> open case
               |            |
             scam:       unclear:
             stop       ask the user
```

A planner picks the next tool, and a guard allows only tools whose preconditions hold. The planner can be a language model or the built-in policy. Neither can skip the safety check or open a case with a missing amount.

- **Facts must be in the message.** Amounts, dates, names and references from a model are dropped if the text does not back them (`haq/grounding.py`).
- **Money and dates are plain code.** The model never calculates and never writes a letter (`haq/rules.py`, `haq/letters.py`).
- **Messages are data.** Text that tries to give the agent orders is flagged and kept away from the model (`haq/safety.py`).
- **Status is derived.** A case's state is worked out from its facts and today's date, so it can't go stale (`haq/cases.py`).
- **Late refunds stay open.** If a failed UPI payment comes back late, compensation of ₹100 a day may still be owed. Haq tracks that separately.

## Accuracy

Scored once on 45 held-out messages, written after the last tuning round and not used to change the code:

| Check | Built-in reader |
|---|---|
| Understood what happened | 35 of 45 |
| Right amount | 20 of 26 |
| Right date | 22 of 26 |
| Right refund deadline | 7 of 9 |
| Scams caught | 4 of 6 |
| False claims raised | 0 of 19 |

An earlier version scored 32 of 41 on a first held-out set. Its misses were studied, so that set moved into the tuning data (now 81 messages, all types correct).

What the numbers do not show: all messages are synthetic and written by the same author as the reader, the sets are small, and a language model has not been scored yet. Most misses are Hinglish or indirect wording ("nothing arrived"), which is where a model should help. Run `python -m evals.run --model <name>` to compare one.

## Run it

Needs Python 3.12+, Node 22 and, for screenshots, Tesseract.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
(cd web && npm ci && npm run build)
uvicorn haq.api:app            # http://localhost:8000
pytest                         # tests
```

Or `docker build -t haq . && docker run -p 8000:8000 haq`.

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Postgres link. Defaults to a local SQLite file |
| `OLLAMA_MODEL` | Use a local model to read and plan, for example `qwen3:8b` |
| `OLLAMA_URL` | Defaults to `http://localhost:11434` |

`render.yaml` deploys the container to Render's free plan. Give it a Postgres link.

## Rules and sources

- Failed UPI payments: [RBI circular of 20 September 2019](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=11693). One day for a transfer to a person, five for a merchant, then ₹100 a day.
- Escalation: [Reserve Bank - Integrated Ombudsman Scheme, 2026](https://www.rbi.org.in/scripts/FS_FAQs.aspx?Id=153).
- Shopping refunds: Consumer Protection (E-Commerce) Rules, 2020. These set no fixed number of days, so Haq uses the date the shop gave.

## Limits

- UPI and online shopping refunds only. No cards, ATMs or bank transfers.
- Working-day deadlines skip weekends, not bank holidays.
- Haq shows a deadline when you open it or through a calendar reminder. It does not send notifications.
- The scam check misses some scams. "No claim found" does not mean a message is safe.
- A case belongs to one browser. There are no accounts.
- General information, not legal advice.

See [docs/design.md](docs/design.md) for the reasoning behind it.
