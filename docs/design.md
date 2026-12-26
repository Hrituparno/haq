# Haq: design

Haq (हक़, "what is rightfully yours") is an AI agent that catches money people in India are owed and forgot to chase.

## Why

A UPI payment fails after the account is debited. A shop says "refund in 5-7 days" and goes quiet. The amounts are small, the rules are obscure and the waiting is the hard part, so people let it go. Haq reads the message, finds the rule, watches the date and prepares the complaint.

## Goals

- Turn a pasted message or screenshot into a tracked claim: who owes, how much, since when, due by when.
- Show the official source for every rule it applies.
- Keep a case moving over weeks: waiting, overdue, complaint, escalation, resolved.
- Publish measured accuracy, including the failures.

## Non-goals (v1)

Bank or inbox connections, card and ATM failures, automatic sending, legal advice.

## What would make it a failure

- Stating an amount or date that is not in the message or computed in code.
- Turning a scam SMS into a "claim", or repeating a scam link to the user.
- Sending anything the user did not approve.

## Approaches considered

| Approach | Trade-off |
|---|---|
| One large prompt that reads, reasons and drafts | Quick, but numbers can be invented and nothing can be tested in isolation |
| **Agent that picks tools, with a guard around them (chosen)** | More code, but the model only handles language; money, dates and permissions stay in tested code |
| Rules only, no model | Reliable and free, but brittle on wording it has not seen |

The third approach is kept as the built-in reader. It powers the free demo, is the fallback when a model fails, and is the baseline a model has to beat.

## Rules in scope

| Case | Deadline | After the deadline |
|---|---|---|
| UPI transfer to a person: debited, not credited | T+1 | ₹100 per day, credited automatically |
| UPI payment to a merchant: debited, no confirmation | T+5 | ₹100 per day, credited automatically |
| Online shopping refund | The date the shop promised | No fixed daily amount |

T is a calendar date. Escalation: bank first, then the RBI Ombudsman once 30 days have passed without a reply. Shops: grievance officer first (one month), then the National Consumer Helpline.

Sources are stored with each rule in `haq/rules.py`.

## Decisions

- Money is stored in paise as integers.
- Every value a model extracts must be backed by the message text, or it is dropped (`haq/grounding.py`).
- Complaint letters are templates filled from the case record. A model never writes a number into a letter.
- Haq prepares letters; the user sends them and tells Haq. No outbound channel exists.
- Each browser gets a random private workspace key, stored on the server only as a hash. No sign-up, and one button deletes everything.
- One container serves the API and the web app, so it fits a single free host.
- The interface follows habits people already have from payment apps: amount first, quick actions, a list of names, a progress line and sheets. The colours, icons and logo are Haq's own, so it cannot be mistaken for a bank or payment app.
- Insights are computed on request from cases and message counts. Messages the agent turns away are counted, never kept.
- Moving the demo date back undoes anything dated later, so the ledger never shows a refund from the future.
- Documents are identified by content, not name. Text from a picture is always shown to the user first, with doubtful numbers named, because one wrong digit in a reference ruins a complaint.
- Every case is confirmed by the user, who can fix any fact or remove it. At the current accuracy, saving silently would be wrong too often.
- Moving the date is a demo feature. It appears only with demo cases and ends with them, so it can't confuse someone tracking real money.
