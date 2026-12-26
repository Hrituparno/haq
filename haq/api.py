"""HTTP API. Also serves the built web app when web/out exists."""

import hashlib
import json
import os
import re
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import cases, documents, edges, guard, hindi, insights, reader, reports, rules, sample
from .agent import Agent, State
from .db import Case, Report, Run, Workspace, _now, delete_unused, make_sessions, wipe
from .letters import letter
from .llm import ModelPlanner, ModelReader, Ollama
from .models import Kind, Reading, Step, nice_date, rupees

ROOT = Path(__file__).resolve().parent.parent
MAX_CASES = 200
DONE = {"ok": True}  # always send a body: empty 204 replies were turned into errors on the live site


def build_agent() -> Agent:
    model = os.getenv("OLLAMA_MODEL")
    if not model:
        return Agent()
    llm = Ollama(os.getenv("OLLAMA_URL", "http://localhost:11434"), model)
    return Agent(ModelReader(llm), ModelPlanner(llm))


Sessions = make_sessions(os.getenv("DATABASE_URL", "sqlite:///haq.db"))
agent = build_agent()


@asynccontextmanager
async def lifespan(_: FastAPI):
    with Sessions() as db:
        delete_unused(db)
        db.commit()
    yield


app = FastAPI(title="Haq", lifespan=lifespan)
guard.install(app, ROOT / "web" / "out")


def database():
    with Sessions() as db:
        yield db


Db = Annotated[Session, Depends(database)]


def workspace(db: Db, x_workspace: Annotated[str, Header()] = "") -> Workspace:
    if not re.fullmatch(r"[A-Za-z0-9-]{32,64}", x_workspace):
        raise HTTPException(400, "Missing workspace key. Reload the page.")
    # The key itself is never stored, so a leaked database does not open anyone's cases.
    key = hashlib.sha256(x_workspace.encode()).hexdigest()
    w = db.get(Workspace, key)
    if w is None:
        w = Workspace(id=key, days_ahead=0)
        db.add(w)
        try:
            db.commit()
        except IntegrityError:  # two first requests at once
            db.rollback()
            w = db.get_one(Workspace, key)
    elif _now().date() != w.last_seen.date():
        w.last_seen = _now()
        db.commit()
    return w


Space = Annotated[Workspace, Depends(workspace)]


def locked(db: Db, w: Space) -> Workspace:
    """One change at a time for each visitor, so a double tap can't save or count something twice."""
    mine = db.execute(select(Workspace).where(Workspace.id == w.id).with_for_update().execution_options(populate_existing=True)
                      ).scalar_one_or_none()
    if mine is None:
        raise HTTPException(409, "Everything was just deleted. Reload the page.")
    return mine


Mine = Annotated[Workspace, Depends(locked)]


def today_for(w: Workspace) -> date:
    return datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=w.days_ahead)


def find(db: Session, w: Workspace, case_id: str) -> Case:
    c = db.get(Case, case_id)
    if c is None or c.workspace != w.id:
        raise HTTPException(404, "This payment was already deleted.")
    return c


def rule_view(r: rules.Rule) -> dict:
    return {"title": r.title, "plain": r.plain, "source": r.source, "url": r.url}


def view(c: Case, today: date) -> dict:
    now = cases.refresh(c, today)
    k = cases.kind(c)
    higher = rules.HELPLINE if k is Kind.SHOPPING_REFUND else rules.OMBUDSMAN
    late = rules.days_late(c.due, min(c.refunded_on or today, today))
    return {
        "id": c.id, "kind": k, "status": now, "party": c.party, "reference": c.reference,
        "amount": rupees(c.amount_paise) if c.amount_paise else None, "amount_paise": c.amount_paise or 0,
        "left_paise": cases.outstanding(c), "back_paise": cases.returned(c), "refused_on": c.refused_on, "reached_on": c.reached_on,
        "reason": c.reason, "undo": cases.STEP_NAMES[c.steps[-1]["what"]] if c.steps else None,
        "unconfirmed": bool(c.unconfirmed), "asked_on": c.asked_on, "ask_raised_on": c.ask_raised_on,
        "ask_refused_on": c.ask_refused_on, "dropped_on": c.dropped_on,
        "claim_from": rules.claim_from(c.asked_on, c.ask_refused_on) if c.asked_on else None,
        "due_about": bool(c.due and (c.promise or {}).get("promised_working_days")),
        "event_date": c.event_date, "date_assumed": c.date_assumed, "due": c.due, "days_late": late,
        "compensation": rupees(cases.owed(c, today)), "compensation_paise": cases.owed(c, today),
        "question": c.question, "complained_on": c.complained_on, "refunded_on": c.refunded_on,
        "escalate_by": rules.escalate_by(k, c.complained_on, c.refused_on) if c.complained_on else None, "sample": c.sample,
        "can_escalate_from": rules.can_escalate_from(k, c.complained_on, c.refused_on) if c.complained_on else None,
        "rule": rule_view(rules.RULES[k]) if k in rules.RULES else None, "higher": rule_view(higher),
        "letter": letter(c, today), "message": c.message, "trace": c.trace,
        "events": [{"on": e.on, "text": e.text} for e in c.events],
    }


def _clean(text: str) -> str:
    """Drop control characters. Postgres refuses some of them outright."""
    text = reader.tidy(text)
    return "".join(ch for ch in text if ch in "\n\t" or ch.isprintable() or ch.isspace()).strip()


def _recent(d: date | None) -> date | None:
    if d and d < rules.RULE_START:
        raise ValueError("too old")
    return d


Text = Annotated[str, AfterValidator(_clean)]
Day = Annotated[date, AfterValidator(_recent)]


class MessageIn(BaseModel):
    text: Annotated[str, Field(max_length=4000), AfterValidator(_clean), Field(min_length=5)]
    received_on: Day | None = None
    example: bool = False  # one of the app's own made-up messages
    answers: edges.Answers = edges.Answers()


class ManualIn(BaseModel):
    kind: Literal["upi_transfer", "upi_merchant", "imps_transfer", "atm_cash", "wallet_payment", "shopping_refund"]
    amount_rupees: float = Field(ge=0.01, le=rules.MAX_PAISE / 100, allow_inf_nan=False)
    event_date: date
    party: Text = Field("", max_length=120)
    reference: Text = Field("", max_length=60)
    promised_by: date | None = None


class AnswerIn(BaseModel):
    value: Text = Field(max_length=40)


class MarkIn(BaseModel):
    what: Literal["complained", "refused", "escalated", "refunded", "partial", "settled", "reached", "compensated", "asked", "dropped"]
    on: date | None = None
    amount_rupees: float | None = Field(None, ge=0.01, le=rules.MAX_PAISE / 100, allow_inf_nan=False)


class ClockIn(BaseModel):
    days: int = Field(ge=0, le=365)


def find_match(mine, r: Reading, today: date) -> tuple[Case | None, bool]:
    """The open case this money settles, and whether it is only part of it.

    Same reference first, then same name, then the oldest case with that amount.
    """
    open_ones = [c for c in mine.filter(Case.refunded_on.is_(None), Case.reached_on.is_(None)).order_by(Case.event_date)
                 if r.amount_paise and c.amount_paise]

    if same_ref := [c for c in open_ones if r.reference and c.reference == r.reference]:
        open_ones = same_ref
    elif r.party and reader.SHOP.fullmatch(r.party):  # a named shop never settles someone else's payment
        open_ones = [c for c in open_ones if not c.party or c.party.lower() == r.party.lower()]

    def rank(c: Case) -> tuple[bool, bool]:
        return (not (r.reference and c.reference == r.reference), not (r.party and c.party and c.party.lower() == r.party.lower()))

    fits = sorted((c for c in open_ones if r.amount_paise in (cases.outstanding(c), cases.outstanding(c) + cases.owed(c, today))), key=rank)
    if fits:
        return fits[0], False
    part = sorted((c for c in open_ones if cases.kind(c) is Kind.SHOPPING_REFUND and not c.question
                   and r.amount_paise < cases.outstanding(c) and rank(c) != (True, True)
                   and not (r.reference and c.reference and r.reference != c.reference)), key=rank)
    return (part[0], True) if part else (None, False)


def already_have(mine, s: State) -> tuple[Case | None, bool]:
    """The case for this same payment, and whether that is certain or worth asking about."""
    r = s.reading
    assert r
    if same := mine.filter_by(message=s.original or s.text).first():
        return same, True
    if r.reference and (same := mine.filter_by(reference=r.reference, amount_paise=r.amount_paise).first()):
        return same, True
    for c in mine.filter_by(amount_paise=r.amount_paise, event_date=r.event_date) if r.amount_paise else []:
        other_ref = r.reference and c.reference and r.reference != c.reference
        other_name = r.party and c.party and r.party.lower().split()[0] != c.party.lower().split()[0]
        if not other_ref and not other_name and (c.kind == Kind.SHOPPING_REFUND) == (r.kind is Kind.SHOPPING_REFUND):
            return c, False
    return None, False


@app.post("/api/messages")
def add_message(body: MessageIn, db: Db, w: Mine) -> dict:
    today = today_for(w)
    received = body.received_on or today
    if received > today:
        raise HTTPException(422, "The message date is in the future.")
    if body.answers.paid_on and not rules.RULE_START <= body.answers.paid_on <= today:
        raise HTTPException(422, "Pick a day that is not in the future." if body.answers.paid_on > today else "That date is too old.")
    if body.answers.which is not None:
        return add_several(body, db, w, received, today)
    out = check_message(body.text, body.answers, body.example, db, w, received, today)
    db.commit()
    return out


def add_several(body: MessageIn, db: Session, w: Workspace, received: date, today: date) -> dict:
    parts = edges.split(hindi.to_english(body.text), received)
    picked = [parts[i] for i in sorted(set(body.answers.which or [])) if 0 <= i < len(parts)]
    if not picked:
        raise HTTPException(422, "Pick at least one payment.")
    done = [check_message(p, edges.Answers(which=[], same="no"), body.example, db, w, received, today, assume_date=True) for p in picked]
    db.commit()
    return {**done[0], "outcome": "several", "cases": [d["case"] for d in done if d["case"]]}


def check_message(text: str, answers: edges.Answers, example: bool, db: Session, w: Workspace, received: date, today: date,
                  assume_date: bool = False) -> dict:
    mine = db.query(Case).filter_by(workspace=w.id)
    found: list = [None, False]

    def match(r: Reading) -> str | None:
        found[:] = find_match(mine, r, today)
        return found[0].id if found[0] else None

    began = time.perf_counter()
    s = agent.run(State(text=text, received=received, today=today, find_match=match, answers=answers, assume_date=assume_date))
    same, certain = already_have(mine, s) if s.outcome in ("case", "needs_info") else (None, False)
    if same and not certain:
        if answers.same is None:
            s.question, s.outcome = "same", "ask"
            s.trace[-1] = Step(tool="ask_first", summary=edges.QUESTIONS["same"])
        elif answers.same == "no":
            same = None
    if s.outcome != "ask" and db.query(Run).filter_by(workspace=w.id).count() < 5000:
        db.add(sample.record(w.id, s, round((time.perf_counter() - began) * 1000), example))
    out = {"outcome": s.outcome, "trace": s.trace, "reasons": s.safety.reasons if s.safety else [],
           "injection": bool(s.safety and s.safety.injection), "case": None, "match": None, "partial": found[1], "duplicate": False,
           "arrived_on": s.reading.event_date if s.reading and s.outcome == "money_back" else None, "cases": [],
           "arrived": rupees(s.reading.amount_paise) if s.reading and s.reading.amount_paise else None,
           "arrived_paise": s.reading.amount_paise if s.reading else None,
           "advice": edges.advice(s.topic, s.text, s.reading) if s.outcome == "help" and s.topic else None,
           "ask": s.question if s.outcome == "ask" else None, "options": []}
    if s.outcome == "ask":
        if s.question == "which":
            out["options"] = edges.options(s.text, received)
        if s.question == "twice":
            out["options"] = reader.references(s.text)
        if s.question == "same" and same:
            out["match"] = view(same, today)
    elif found[0]:
        out["match"] = view(found[0], today)
    elif s.outcome in ("case", "needs_info"):
        if same:
            out |= {"case": view(same, today), "duplicate": True}
        else:
            check_room(db, w)
            c = cases.open_case(w.id, s)
            c.sample, c.unconfirmed = example, True if not assume_date else None
            db.add(c)
            db.flush()
            out["case"] = view(c, today)
    return out


def check_room(db: Session, w: Workspace) -> None:
    if db.query(Case).filter_by(workspace=w.id).count() >= MAX_CASES:
        raise HTTPException(409, "You have reached 200 cases. Delete some to add more.")


def facts(body: ManualIn, today: date) -> Reading:
    if body.event_date > today:
        raise HTTPException(422, "That date is in the future.")
    if body.event_date < rules.RULE_START:
        raise HTTPException(422, f"These rules began on {nice_date(rules.RULE_START)}. Enter a later date.")
    if body.promised_by and body.promised_by < body.event_date:
        raise HTTPException(422, "The promised date is before the refund was started.")
    return Reading(kind=Kind(body.kind), amount_paise=round(body.amount_rupees * 100), event_date=body.event_date,
                   party=body.party or None, reference=body.reference or None,
                   promised_by=body.promised_by if body.kind == "shopping_refund" else None)


@app.put("/api/cases/{case_id}")
def correct(case_id: str, body: ManualIn, db: Db, w: Mine) -> dict:
    """The user corrects what the agent read. Their word replaces every fact and the deadline is worked out again."""
    r = facts(body, today_for(w))
    return _change(db, w, case_id, lambda c, t: cases.correct(c, r, t))


@app.post("/api/cases")
def add_by_hand(body: ManualIn, db: Db, w: Mine) -> dict:
    """For messages the agent misreads: the user states the facts, the same rules apply."""
    today = today_for(w)
    r = facts(body, today)
    check_room(db, w)
    s = State(text="Entered by hand.", received=today, today=today, reading=r,
              due=rules.deadline(r.kind, body.event_date, r))
    s.note("entered_by_hand", "You gave the facts yourself.")
    s.note("find_rule", f"{rules.RULES[r.kind].title}: {rules.RULES[r.kind].source}.")
    c = cases.open_case(w.id, s)
    db.add(c)
    db.flush()
    out = view(c, today)
    db.commit()
    return out


@app.post("/api/documents")
def read_document(file: UploadFile, w: Space) -> documents.Document:
    """Return the text in a file so the user can check it before the agent sees it. The file is not kept."""
    try:
        doc = documents.read(file.file.read(documents.MAX_FILE + 1))
    except documents.Unreadable as e:
        raise HTTPException(e.code, str(e)) from None
    if doc.received_on and not rules.RULE_START <= doc.received_on <= today_for(w):
        doc.received_on = None
    return doc


@app.get("/api/cases")
def list_cases(db: Db, w: Space) -> dict:
    today = today_for(w)
    items = [view(c, today) for c in db.query(Case).filter_by(workspace=w.id).order_by(Case.created_at.desc())]
    db.commit()
    return {"today": today, "days_ahead": w.days_ahead, "cases": items}


@app.post("/api/cases/{case_id}/answer")
def answer(case_id: str, body: AnswerIn, db: Db, w: Mine) -> dict:
    return _change(db, w, case_id, lambda c, t: cases.answer(c, body.value, t))


@app.post("/api/cases/{case_id}/mark")
def mark(case_id: str, body: MarkIn, db: Db, w: Mine) -> dict:
    paise = round(body.amount_rupees * 100) if body.amount_rupees else None

    def step(c: Case, t: date) -> None:
        if not cases.just_done(c, body.what, body.on or t, paise):
            cases.mark(c, body.what, body.on or t, t, paise)

    return _change(db, w, case_id, step)


@app.post("/api/cases/{case_id}/confirm")
def confirm(case_id: str, db: Db, w: Mine) -> dict:
    """The user checked what the agent read. Until then the payment is not counted."""
    return _change(db, w, case_id, lambda c, t: setattr(c, "unconfirmed", None))


@app.post("/api/cases/{case_id}/undo")
def undo(case_id: str, db: Db, w: Mine) -> dict:
    return _change(db, w, case_id, cases.undo)


class CleanIn(BaseModel):
    text: Annotated[str, Field(max_length=4000), AfterValidator(_clean), Field(min_length=5)]


class ReportIn(CleanIn):
    outcome: Literal["scam", "not_a_claim", "help", "ask", "needs_info", "case", "money_back", "several"]
    problem: Literal["missed", "wrong_facts", "wrong_type", "other"]


@app.post("/api/reports/clean")
def clean_report(body: CleanIn, w: Space) -> dict:
    """The message with names and numbers taken out, for the user to check before sending. Nothing is saved."""
    return {"text": reports.clean(body.text)}


@app.post("/api/reports")
def send_report(body: ReportIn, db: Db, w: Space) -> dict:
    """Save what the user agreed to send. Cleaned again, and not linked to the workspace."""
    if db.query(Report).count() < 2000:
        db.add(Report(on=today_for(w), text=reports.clean(body.text), outcome=body.outcome, problem=body.problem))
        db.commit()
    return DONE


def _change(db: Session, w: Workspace, case_id: str, do) -> dict:
    c, today = find(db, w, case_id), today_for(w)
    try:
        do(c, today)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    out = view(c, today)
    db.commit()
    return out


@app.delete("/api/cases/{case_id}")
def delete_case(case_id: str, db: Db, w: Mine) -> dict:
    db.delete(find(db, w, case_id))
    db.commit()
    return DONE


@app.get("/api/cases/{case_id}/reminder.ics")
def reminder(case_id: str, db: Db, w: Space) -> Response:
    """A calendar entry for the morning after the deadline, so nobody has to remember to look."""
    c = find(db, w, case_id)
    if not c.due:
        raise HTTPException(422, "This case has no deadline yet.")
    day = c.due + timedelta(days=1)

    def esc(s: str) -> str:
        return re.sub(r"[\r\n]+", " ", s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")

    title = f"Check if {rupees(c.amount_paise or 0)} came back" + (f" ({c.party})" if c.party else "")
    ics = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Haq//EN", "BEGIN:VEVENT", f"UID:{c.id}@haq",
        f"DTSTAMP:{_now():%Y%m%dT%H%M%SZ}", f"DTSTART;VALUE=DATE:{day:%Y%m%d}", f"SUMMARY:{esc(title)}",
        f"DESCRIPTION:{esc(f'It was due by {nice_date(c.due)}. Open Haq to see your next step.')}",
        "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:PT9H", "DESCRIPTION:Haq", "END:VALARM",
        "END:VEVENT", "END:VCALENDAR", ""])
    return Response(ics, media_type="text/calendar")


@app.post("/api/clock")
def set_clock(body: ClockIn, db: Db, w: Mine) -> dict:
    """Demo control: move this workspace's date. Going back undoes whatever was dated later."""
    move_clock(db, w, body.days)
    db.commit()
    return list_cases(db, w)


def move_clock(db: Session, w: Workspace, days: int) -> None:
    back = days < w.days_ahead
    w.days_ahead = days
    if back:
        today = today_for(w)
        for c in db.query(Case).filter_by(workspace=w.id):
            if not cases.rewind(c, today):
                db.delete(c)
        db.execute(delete(Run).where(Run.workspace == w.id, Run.on > today))


@app.get("/api/insights")
def get_insights(db: Db, w: Space, months: Annotated[int, Query(ge=1, le=12)] = 6) -> dict:
    return insights.build(db.query(Case).filter_by(workspace=w.id).all(), db.query(Run).filter_by(workspace=w.id).all(),
                          today_for(w), months)


@app.post("/api/sample")
def add_sample(db: Db, w: Mine) -> dict:
    """Fill the ledger with made-up history. Does nothing if it is already there."""
    if db.query(Run).filter_by(workspace=w.id, sample=True).count() < len(sample.HISTORY):
        check_room(db, w)
        db.add_all(sample.load(w.id, today_for(w)))
        db.commit()
    return DONE


@app.delete("/api/sample")
def remove_sample(db: Db, w: Mine) -> dict:
    for c in db.query(Case).filter_by(workspace=w.id, sample=True):
        db.delete(c)
    db.execute(delete(Run).where(Run.workspace == w.id, Run.sample))
    db.flush()
    move_clock(db, w, 0)  # skipping ahead belongs to the demo, so it ends with it
    db.commit()
    return DONE


@app.delete("/api/workspace")
def delete_everything(db: Db, w: Mine) -> dict:
    wipe(db, w.id)
    db.commit()
    return DONE


@app.get("/api/accuracy")
def accuracy() -> dict:
    path = ROOT / "evals" / "results.json"
    if not path.exists():
        raise HTTPException(404, "No results yet.")
    return json.loads(path.read_text())


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


if (ROOT / "web" / "out").is_dir():
    app.mount("/", StaticFiles(directory=ROOT / "web" / "out", html=True))
else:
    @app.get("/", response_class=HTMLResponse)
    def not_built() -> str:
        return ("<h1>Haq is running, but the web app isn't built yet</h1>"
                "<p>In the <b>web</b> folder, run <code>npm ci</code> and then <code>npm run build</code>. "
                "Then restart this server.</p><p>The API is ready: <a href='/docs'>/docs</a></p>")
