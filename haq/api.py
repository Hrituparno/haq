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
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import cases, documents, guard, insights, rules, sample
from .agent import Agent, State
from .db import Case, Run, Workspace, _now, delete_unused, make_sessions, wipe
from .letters import letter
from .llm import ModelPlanner, ModelReader, Ollama
from .models import Kind, Reading, nice_date, rupees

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


def today_for(w: Workspace) -> date:
    return datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=w.days_ahead)


def find(db: Session, w: Workspace, case_id: str) -> Case:
    c = db.get(Case, case_id)
    if c is None or c.workspace != w.id:
        raise HTTPException(404, "That case does not exist.")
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
        "event_date": c.event_date, "date_assumed": c.date_assumed, "due": c.due, "days_late": late,
        "compensation": rupees(cases.owed(c, today)), "compensation_paise": cases.owed(c, today),
        "question": c.question, "complained_on": c.complained_on, "refunded_on": c.refunded_on,
        "escalate_by": rules.escalate_by(k, c.complained_on) if c.complained_on else None, "sample": c.sample,
        "can_escalate_from": rules.can_escalate_from(k, c.complained_on) if c.complained_on else None,
        "rule": rule_view(rules.RULES[k]) if k in rules.RULES else None, "higher": rule_view(higher),
        "letter": letter(c, today), "message": c.message, "trace": c.trace,
        "events": [{"on": e.on, "text": e.text} for e in c.events],
    }


def _clean(text: str) -> str:
    """Drop control characters. Postgres refuses some of them outright."""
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


class ManualIn(BaseModel):
    kind: Literal["upi_transfer", "upi_merchant", "shopping_refund"]
    amount_rupees: float = Field(ge=0.01, le=rules.MAX_PAISE / 100, allow_inf_nan=False)
    event_date: date
    party: Text = Field("", max_length=120)
    reference: Text = Field("", max_length=60)
    promised_by: date | None = None


class AnswerIn(BaseModel):
    value: Text = Field(max_length=40)


class MarkIn(BaseModel):
    what: Literal["complained", "escalated", "refunded", "compensated"]
    on: date | None = None


class ClockIn(BaseModel):
    days: int = Field(ge=0, le=365)


@app.post("/api/messages")
def add_message(body: MessageIn, db: Db, w: Space) -> dict:
    today = today_for(w)
    received = body.received_on or today
    if received > today:
        raise HTTPException(422, "The message date is in the future.")
    mine = db.query(Case).filter_by(workspace=w.id)

    def find_match(r: Reading) -> str | None:
        """Same reference first, then same name, then the oldest case with that amount."""
        fits = [c for c in mine.filter(Case.refunded_on.is_(None)).order_by(Case.event_date) if r.amount_paise and c.amount_paise
                and r.amount_paise in (c.amount_paise, c.amount_paise + cases.owed(c, today))]
        fits.sort(key=lambda c: (not (r.reference and c.reference == r.reference),
                                 not (r.party and c.party and c.party.lower() == r.party.lower())))
        return fits[0].id if fits else None

    began = time.perf_counter()
    s = agent.run(State(text=body.text, received=received, today=today, find_match=find_match))
    if db.query(Run).filter_by(workspace=w.id).count() < 5000:
        db.add(sample.record(w.id, s, round((time.perf_counter() - began) * 1000), body.example))
    out = {"outcome": s.outcome, "trace": s.trace, "reasons": s.safety.reasons if s.safety else [],
           "injection": bool(s.safety and s.safety.injection), "case": None, "match": None, "duplicate": False,
           "arrived_on": s.reading.event_date if s.reading and s.outcome == "money_back" else None}
    if s.match_id:
        out["match"] = view(find(db, w, s.match_id), today)
    if s.outcome in ("case", "needs_info") and s.reading:
        same = mine.filter_by(message=s.text).first()
        if not same and s.reading.reference:
            same = mine.filter_by(reference=s.reading.reference, amount_paise=s.reading.amount_paise).first()
        if same:
            out |= {"case": view(same, today), "duplicate": True}
        else:
            check_room(db, w)
            c = cases.open_case(w.id, s)
            c.sample = body.example
            db.add(c)
            db.flush()
            out["case"] = view(c, today)
    db.commit()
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
def correct(case_id: str, body: ManualIn, db: Db, w: Space) -> dict:
    """The user corrects what the agent read. Their word replaces every fact and the deadline is worked out again."""
    r = facts(body, today_for(w))
    return _change(db, w, case_id, lambda c, t: cases.correct(c, r, t))


@app.post("/api/cases")
def add_by_hand(body: ManualIn, db: Db, w: Space) -> dict:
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
def answer(case_id: str, body: AnswerIn, db: Db, w: Space) -> dict:
    return _change(db, w, case_id, lambda c, t: cases.answer(c, body.value, t))


@app.post("/api/cases/{case_id}/mark")
def mark(case_id: str, body: MarkIn, db: Db, w: Space) -> dict:
    return _change(db, w, case_id, lambda c, t: cases.mark(c, body.what, body.on or t, t))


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
def delete_case(case_id: str, db: Db, w: Space) -> dict:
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
def set_clock(body: ClockIn, db: Db, w: Space) -> dict:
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
def add_sample(db: Db, w: Space) -> dict:
    """Fill the ledger with made-up history. Does nothing if it is already there."""
    if db.query(Run).filter_by(workspace=w.id, sample=True).count() < len(sample.HISTORY):
        check_room(db, w)
        db.add_all(sample.load(w.id, today_for(w)))
        db.commit()
    return DONE


@app.delete("/api/sample")
def remove_sample(db: Db, w: Space) -> dict:
    for c in db.query(Case).filter_by(workspace=w.id, sample=True):
        db.delete(c)
    db.execute(delete(Run).where(Run.workspace == w.id, Run.sample))
    db.flush()
    move_clock(db, w, 0)  # skipping ahead belongs to the demo, so it ends with it
    db.commit()
    return DONE


@app.delete("/api/workspace")
def delete_everything(db: Db, w: Space) -> dict:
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
