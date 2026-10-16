"""BEC-Guard AI backend. Run: uvicorn app:app --reload
Env: API_KEY (required, shared with the add-on), ADMIN_PASSWORD (enables /dashboard), DATABASE_URL (optional)."""
import hmac
import os
from datetime import datetime, timezone
from pathlib import Path

import joblib
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import JSON, DateTime, String, Text, UniqueConstraint, create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

import engine
import nlp
from company import CHAIN_WINDOW, COMPANY_DOMAIN

import utils.transport
import utils.session
URL = os.environ.get("DATABASE_URL", "sqlite:///bec.db").replace("postgresql://", "postgresql+psycopg://", 1)
db = create_engine(URL)
API_KEY = os.environ["API_KEY"]
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")  # empty = dashboard locked
TEXT = joblib.load(nlp.PATH)
MODEL = joblib.load(Path(__file__).with_name("model.joblib"))
assert MODEL["features"] == engine.FEATURES, "model.joblib is stale, run: python train.py"


def naive_utc(dt):  # ponytail: store naive UTC so SQLite and Postgres behave the same
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def aware(dt):
    return dt.replace(tzinfo=timezone.utc)


class Base(DeclarativeBase):
    pass


class Contact(Base):  # behavior baseline: who normally sends this employee which request types
    __tablename__ = "contacts"
    __table_args__ = (UniqueConstraint("employee", "sender", "request_type"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    employee: Mapped[str] = mapped_column(String(320), index=True)
    sender: Mapped[str] = mapped_column(String(320))
    request_type: Mapped[str] = mapped_column(String(32))
    n: Mapped[int] = mapped_column(default=1)


class Event(Base):  # attack-chain events: suspicious_login, new_sender, impersonation, payment, ..., reported
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime, index=True)
    employee: Mapped[str] = mapped_column(String(320))
    entity: Mapped[str] = mapped_column(String(320))
    domain: Mapped[str] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(32))
    analysis_id: Mapped[int | None]


class Analysis(Base):
    __tablename__ = "analyses"
    __table_args__ = (UniqueConstraint("user", "message_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime)
    user: Mapped[str] = mapped_column(String(320))
    employee: Mapped[str] = mapped_column(String(320))
    message_id: Mapped[str] = mapped_column(String(200))
    sender: Mapped[str] = mapped_column(String(320))
    subject: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)  # client asked to keep full bodies; the proposal (5.3) says not to
    score: Mapped[int]
    level: Mapped[str] = mapped_column(String(16))
    result: Mapped[dict] = mapped_column(JSON)  # reasons, chain, action, SHAP values
    features: Mapped[dict] = mapped_column(JSON)
    reported: Mapped[bool] = mapped_column(default=False)


Base.metadata.create_all(db)


def auth(x_api_key: str = Header("")):
    # ponytail: one shared key held by the add-on; upgrade to verifying ScriptApp.getIdentityToken() per user
    if not hmac.compare_digest(x_api_key.encode(), API_KEY.encode()):
        raise HTTPException(401, "bad api key")


app = FastAPI(title="BEC-Guard AI")
api = APIRouter(dependencies=[Depends(auth)])  # the add-on's endpoints


class Mail(BaseModel):
    user: str = Field(max_length=320)
    message_id: str = Field(max_length=200)
    sender: str = Field(max_length=500)
    reply_to: str = Field("", max_length=500)
    subject: str = Field("", max_length=1000)
    body: str = Field("", max_length=100_000)
    date: datetime


class Report(BaseModel):
    user: str = Field(max_length=320)
    message_id: str = Field(max_length=200)


def find(s, user, message_id):
    return s.scalar(select(Analysis).where(Analysis.user == user, Analysis.message_id == message_id))


def out(a):
    return {"score": a.score, "level": a.level, "reported": a.reported,
            **{k: a.result[k] for k in ("reasons", "chain", "action")}}


@api.post("/analyze")
def analyze(m: Mail):
    if m.date.tzinfo is None:
        raise HTTPException(422, "date must include a timezone")
    with Session(db) as s:
        if old := find(s, m.user, m.message_id):  # same email opened again -> same answer
            return out(old)
        contacts = {}
        for c in s.scalars(select(Contact).where(Contact.employee == engine.employee_of(m.user))):
            contacts.setdefault(c.sender, set()).add(c.request_type)
        # ponytail: loads every event in the window and filters in engine.py; filter by entity in SQL at scale
        rows = s.scalars(select(Event).where(Event.ts >= naive_utc(m.date - CHAIN_WINDOW),
                                             Event.ts <= naive_utc(m.date)))
        events = [(aware(e.ts), e.entity, e.domain, e.kind) for e in rows]
        x, info = engine.extract(m.model_dump(), contacts, events, TEXT)
        r = engine.score(MODEL, x, info)
        a = Analysis(ts=naive_utc(datetime.now(timezone.utc)), user=m.user, employee=info["employee"],
                     message_id=m.message_id, sender=info["sender"], subject=m.subject, body=m.body,
                     score=r["score"], level=r["level"], result=r, features=x)
        s.add(a)
        s.flush()
        if r["level"] == "low":  # only clean emails teach the baseline, so attackers can't train it
            c = s.scalar(select(Contact).where(Contact.employee == info["employee"], Contact.sender == info["sender"],
                                               Contact.request_type == info["kind"]))
            if c:
                c.n += 1
            else:
                s.add(Contact(employee=info["employee"], sender=info["sender"], request_type=info["kind"]))
        else:
            s.add_all(Event(ts=naive_utc(m.date), employee=info["employee"], entity=info["sender"],
                            domain=info["domain"], kind=k, analysis_id=a.id) for k in info["kinds"])
        s.commit()
        return out(a)


@api.post("/report")
def report(r: Report):
    with Session(db) as s:
        a = find(s, r.user, r.message_id)
        if not a:
            raise HTTPException(404, "analyze the email first")
        if not a.reported:
            a.reported = True
            s.add(Event(ts=naive_utc(datetime.now(timezone.utc)), employee=a.employee, entity=a.sender,
                        domain=engine.domain_of(a.sender), kind="reported", analysis_id=a.id))
            s.commit()
    return {"ok": True}


def row(a):
    return {"id": a.id, "ts": a.ts, "employee": a.employee, "sender": a.sender, "subject": a.subject, **out(a)}


def alert_rows(s, limit):
    """Saved alerts for review: High/Critical results and anything a user reported."""
    return [row(a) for a in s.scalars(select(Analysis).where(Analysis.level.in_(["high", "critical"]) | Analysis.reported)
                                      .order_by(Analysis.id.desc()).limit(min(limit, 500)))]


@api.get("/alerts")
def alerts(limit: int = 100):
    with Session(db) as s:
        return alert_rows(s, limit)


app.include_router(api)
basic = HTTPBasic()


def admin(c: HTTPBasicCredentials = Depends(basic)):
    ok = hmac.compare_digest(c.username.encode(), b"admin") & hmac.compare_digest(c.password.encode(),
                                                                                  ADMIN_PASSWORD.encode())
    if not (ADMIN_PASSWORD and ok):
        raise HTTPException(401, "admin login required", headers={"WWW-Authenticate": "Basic"})


STATIC = Path(__file__).with_name("static")  # React build output of ../dashboard (npm run build)


@app.get("/dashboard", dependencies=[Depends(admin)])
def dashboard():
    return FileResponse(STATIC / "index.html")


# JS/CSS bundles only; every piece of data still comes from /admin/data behind the password.
app.mount("/dashboard/assets", StaticFiles(directory=STATIC / "assets", check_dir=False), name="assets")


@app.get("/admin/data", dependencies=[Depends(admin)])
def admin_data():
    with Session(db) as s:
        counts = dict(s.execute(select(Analysis.level, func.count()).group_by(Analysis.level)).all())
        recent = [row(a) for a in s.scalars(select(Analysis).order_by(Analysis.id.desc()).limit(50))]
        groups = {}  # same rule as engine.extract: outside senders link by domain, colleagues by address
        since = naive_utc(datetime.now(timezone.utc) - CHAIN_WINDOW)
        for e in s.scalars(select(Event).where(Event.ts >= since).order_by(Event.ts)):
            groups.setdefault(e.domain if e.domain != COMPANY_DOMAIN else e.entity, []).append(e)
        chains = [{"key": k, "last": v[-1].ts, "employees": sorted({e.employee for e in v}),
                   "steps": [engine.LABELS[e.kind] for e in v]} for k, v in groups.items() if len(v) > 1]
        return {"counts": counts, "alerts": alert_rows(s, 50), "recent": recent,
                "chains": sorted(chains, key=lambda c: c["last"], reverse=True)}
