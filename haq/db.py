"""Storage. Postgres in production, SQLite on a laptop."""

import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import JSON, BigInteger, Date, DateTime, ForeignKey, String, Text, create_engine, delete
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker
from sqlalchemy.pool import StaticPool


def _now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Workspace(Base):
    __tablename__ = "workspaces"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    days_ahead: Mapped[int] = mapped_column(default=0)  # demo clock
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Case(Base):
    __tablename__ = "cases"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid.uuid4().hex)
    workspace: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    message: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(20))
    amount_paise: Mapped[int | None] = mapped_column(BigInteger)
    event_date: Mapped[date] = mapped_column(Date)
    date_assumed: Mapped[bool] = mapped_column(default=False)
    party: Mapped[str | None] = mapped_column(String(120))
    reference: Mapped[str | None] = mapped_column(String(60))
    due: Mapped[date | None] = mapped_column(Date)
    question: Mapped[str | None] = mapped_column(String(20))
    promise: Mapped[dict | None] = mapped_column(JSON)
    complained_on: Mapped[date | None] = mapped_column(Date)
    escalated_on: Mapped[date | None] = mapped_column(Date)
    refunded_on: Mapped[date | None] = mapped_column(Date)
    compensated_on: Mapped[date | None] = mapped_column(Date)
    last_status: Mapped[str | None] = mapped_column(String(20))
    sample: Mapped[bool] = mapped_column(default=False)
    trace: Mapped[list] = mapped_column(JSON, default=list)
    events: Mapped[list["Event"]] = relationship(
        order_by="Event.id", cascade="all, delete-orphan", passive_deletes=True)


class Event(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    on: Mapped[date] = mapped_column(Date)
    text: Mapped[str] = mapped_column(Text)


class Run(Base):
    """One message checked by the agent. Counts only: the message itself is never kept here."""

    __tablename__ = "runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    workspace: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    on: Mapped[date] = mapped_column(Date)
    outcome: Mapped[str] = mapped_column(String(20))
    reader: Mapped[str | None] = mapped_column(String(40))
    millis: Mapped[int]
    asked: Mapped[bool] = mapped_column(default=False)
    dropped: Mapped[bool] = mapped_column(default=False)
    blocked: Mapped[bool] = mapped_column(default=False)
    sample: Mapped[bool] = mapped_column(default=False)


def make_sessions(url: str):
    # Hosts hand out postgres:// or postgresql:// links; SQLAlchemy needs the driver named.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix):]
    extra: dict = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        extra = {"connect_args": {"check_same_thread": False}}
        if url in ("sqlite://", "sqlite:///:memory:"):
            extra["poolclass"] = StaticPool
    engine = create_engine(url, **extra)
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


def wipe(db, workspace: str) -> None:
    ids = [c.id for c in db.query(Case.id).filter_by(workspace=workspace)]
    db.execute(delete(Event).where(Event.case_id.in_(ids)))
    db.execute(delete(Case).where(Case.workspace == workspace))
    db.execute(delete(Run).where(Run.workspace == workspace))
    db.execute(delete(Workspace).where(Workspace.id == workspace))


def delete_unused(db, days: int = 30) -> int:
    """Remove workspaces nobody has opened for a while."""
    old = [w.id for w in db.query(Workspace.id).filter(Workspace.last_seen < _now() - timedelta(days=days))]
    for w in old:
        wipe(db, w)
    return len(old)
