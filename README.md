# Haq (हक़)

An agent that catches money you are owed and forgot to chase: failed UPI payments and late shopping refunds in India.

Show it a message or a document. It works out who owes you, finds the official rule, watches the deadline and prepares the complaint. You confirm the facts and send it yourself.

**[Try it live](https://haq-38wg.onrender.com)** and tap "See it with demo payments". The free server sleeps when idle, so the first visit can take a minute.

![Haq on a phone: payments as colour bands, a late payment gaining ₹100 a day, and the agent showing its checks](docs/images/app.png)

**What to look at**

- **An agent that can't skip its checks.** A planner chooses each step and a guard refuses any that isn't allowed yet: [`haq/agent.py`](haq/agent.py)
- **No invented facts.** Amounts, dates and names that aren't in the message are dropped: [`haq/grounding.py`](haq/grounding.py)
- **Accuracy measured on unseen messages, failures included.** Four rounds, with checks on messages other people wrote: [results](#accuracy)
- **Built for mistakes.** The reader still makes mistakes, so you confirm or fix every case before relying on it.

> **Where the AI is:** the agent can read with a language model through Ollama, or with a built-in reader made of pattern rules. The built-in reader is the default, and every score below is for it. No language model has been scored yet.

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

## The screens

Each payment is a band of colour, sized by its amount: red needs you, blue is waiting, yellow has a question and green is back. Open one and every late day is a ₹100 coin. When you add a message, the agent shows each check it made and asks "Did I read this right?" before you rely on it.

![Haq on a wide screen](docs/images/desktop.png)

## Documents

![Uploading a document, checking the text, and the result](docs/images/documents.png)

Upload a PDF, scan, photo, screenshot, email, Word or text file (`haq/documents.py`). Haq recognises the type from the content, turns sideways and tilted photos the right way up, handles dark mode, and keeps only the parts about money from long documents. Numbers it is unsure of are read twice, and any still in doubt are shown to you to check. Locked PDFs and unclear photos get a clear reason instead of a guess. Files are read once and not kept.

## Insights

The Insights screen shows how much came back, month by month, who keeps you waiting, what compensation may be unclaimed, and what the agent did with each message. It is worked out from your cases each time you open it (`haq/insights.py`). The demo fills it with made-up history, which goes through the real agent and is labelled as demo data.

![Insights screen](docs/images/insights.png)

## Accuracy

Scored once on 60 messages written before the last round of changes. 17 of them are in Hindi script:

| Check | Built-in reader |
|---|---|
| Understood what happened | 56 of 60 |
| Right amount | 25 of 31 |
| Right date | 28 of 31 |
| Right refund deadline | 9 of 10 |
| Scams caught | 9 of 10 |
| False claims raised | 0 of 29 |

The version before scored 33 of 60, partly because it could not read Hindi script.

**Read this score with care.** The same person wrote the messages and the rules, so it is probably higher than it would be on real ones. Two checks used bank alerts from open-source SMS parsers, which nobody here wrote. The alerts themselves are not copied into this repo.

| Alerts written by others | Before | After |
|---|---|---|
| 438 ordinary alerts: false claims | 0 | 0 |
| The same 438: needless questions | 37 | 5 |
| 63 UPI alerts with "it failed" added after them: right kind and amount | not measured | 61 |

"Before" here is midway through this round, when the first run showed the problem.

**How it moved.** Each round used a new unseen set. Its misses were then studied and the set moved into the tuning data (now 176 messages).

| Round | Unseen messages understood |
|---|---|
| 1 | 32 of 41 (78%) |
| 2 | 35 of 45 (78%) |
| 3 | 35 of 50 (70%) |
| 4 | 56 of 60 (93%) |

Rounds 1 to 3 added patterns and barely moved. Round 4 changed the approach: when Haq is unsure it asks what went wrong, it ignores the help lines banks add to every alert, and a small word list reads Hindi script (`haq/hindi.py`). A language model reader is supported but not yet scored. With Ollama running, this scores one and shows it next to the built-in reader in the app:

```bash
python -m evals.run --model qwen3:8b --save
```

All messages are synthetic and written by the same author as the reader, and the sets are small.

### Awkward messages

Real messages are messy: "1.5 lakh", three payments in one SMS, a friend's payment, a refund paid as store credit, "I never made this payment". Haq now ends each one in one of three ways: it handles it, asks one question, or says who to contact. The code is in [`haq/edges.py`](haq/edges.py).

| Messages | Before | After |
|---|---|---|
| 48 written before the fixes, scored once | 9 | 45 |
| 26 more, written before the second audit's fixes | 8 | 25 |

The misses were fixed afterwards, so the scores above are the fair ones. The same person wrote the messages and the fixes, so real messages may score lower. "Before" is low partly because the old version had no advice to give. Run it with `python -m evals.edges`. The 43 messages the fixes were built for are tests now.

When Haq still gets one wrong, the user can send it. They see a copy with names and numbers removed, can edit it, and it isn't linked to them. `python -m haq.reports` lists what was sent.

## Protection

Request limits per visitor, one image read at a time, a size cap on uploads, a strict content security policy, and private keys stored only as hashes. Changes for one visitor run one at a time, so a double tap can't save or count money twice. `tests/test_audit.py` and `tests/test_edges.py` cover the problems found in two audits.

## Run it

Needs Python 3.12+, Node 22 and, for photos and scans, [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html).

**1. Build the web app** (any system):

```bash
cd web
npm ci
npm run build
cd ..
```

**2. Start Haq.** On Mac or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn haq.api:app
```

On Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m uvicorn haq.api:app
```

Open http://localhost:8000. Run the tests with `python -m pytest`.

Or `docker build -t haq . && docker run -p 8000:8000 haq`.

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Postgres link. Defaults to a local SQLite file |
| `OLLAMA_MODEL` | Use a local model to read and plan, for example `qwen3:8b` |
| `CLIENT_IP_HEADER` | Header that holds the visitor's address when a trusted proxy sets it |
| `RATE_LIMIT` | Set to `off` to disable request limits |
| `OLLAMA_URL` | Defaults to `http://localhost:11434` |

`render.yaml` deploys the container to Render's free plan. Give it a Postgres link.

## Rules and sources

- Failed UPI payments: [RBI circular of 20 September 2019](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=11693). One day for a transfer to a person, five for a merchant, then ₹100 a day. The same circular covers IMPS (one day), ATMs (five days) and paying a shop from the same wallet (one day).
- Escalation: [Reserve Bank - Integrated Ombudsman Scheme, 2026](https://www.rbi.org.in/scripts/FS_FAQs.aspx?Id=153). File within 90 days after the 30-day wait, or after the bank refuses.
- Shopping refunds: Consumer Protection (E-Commerce) Rules, 2020. These set no fixed number of days, so Haq uses the date the shop gave.

## Limits

- Cards, FASTag, NEFT, wrong transfers and payments you did not make are explained, not tracked.
- A shop's working-day deadline skips weekends and national holidays. State holidays differ, so it is shown as approximate.
- Reads English and everyday Hindi, in either script. Other languages get the form instead.
- Haq shows a deadline when you open it or through a calendar reminder. It does not send notifications.
- The scam check misses some scams. "No claim found" does not mean a message is safe.
- A case belongs to one browser. There are no accounts.
- General information, not legal advice.

See [docs/design.md](docs/design.md) for the reasoning behind it.
