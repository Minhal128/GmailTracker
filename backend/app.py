"""BEC-Guard AI backend. Run: uvicorn app:app --reload   (env: API_KEY required, DATABASE_URL optional)"""
import hmac
import os
from datetime import datetime, timezone
from pathlib import Path

import joblib
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import JSON, DateTime, String, Text, UniqueConstraint, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

import engine

import utils.transport
import utils.session
URL = os.environ.get("DATABASE_URL", "sqlite:///bec.db").replace("postgresql://", "postgresql+psycopg://", 1)
db = create_engine(URL)
API_KEY = os.environ["API_KEY"]
MODEL = joblib.load(Path(__file__).with_name("model.joblib"))
assert MODEL["features"] == engine.FEATURES, "model.joblib is stale, run: python train.py"


class Base(DeclarativeBase):
    pass


class Analysis(Base):
    __tablename__ = "analyses"
    __table_args__ = (UniqueConstraint("user", "message_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime)  # naive UTC
    user: Mapped[str] = mapped_column(String(320))
    message_id: Mapped[str] = mapped_column(String(200))
    sender: Mapped[str] = mapped_column(String(320))
    subject: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)  # client asked to keep full bodies; the proposal (5.3) says not to
    score: Mapped[int]
    level: Mapped[str] = mapped_column(String(16))
    result: Mapped[dict] = mapped_column(JSON)  # reasons, action, SHAP values
    features: Mapped[dict] = mapped_column(JSON)


Base.metadata.create_all(db)


def auth(x_api_key: str = Header("")):
    # ponytail: one shared key held by the add-on; upgrade to verifying ScriptApp.getIdentityToken() per user
    if not hmac.compare_digest(x_api_key.encode(), API_KEY.encode()):
        raise HTTPException(401, "bad api key")


app = FastAPI(title="BEC-Guard AI", dependencies=[Depends(auth)])


class Mail(BaseModel):
    user: str = Field(max_length=320)
    message_id: str = Field(max_length=200)
    sender: str = Field(max_length=500)
    reply_to: str = Field("", max_length=500)
    subject: str = Field("", max_length=1000)
    body: str = Field("", max_length=100_000)


def out(a):
    return {"score": a.score, "level": a.level, "reasons": a.result["reasons"], "action": a.result["action"]}


@app.post("/analyze")
def analyze(m: Mail):
    with Session(db) as s:
        old = s.scalar(select(Analysis).where(Analysis.user == m.user, Analysis.message_id == m.message_id))
        if old:  # same email opened again -> same answer
            return out(old)
        x, info = engine.extract(m.model_dump())
        r = engine.score(MODEL, x, info)
        a = Analysis(ts=datetime.now(timezone.utc).replace(tzinfo=None), user=m.user, message_id=m.message_id,
                     sender=info["sender"], subject=m.subject, body=m.body, score=r["score"], level=r["level"],
                     result=r, features=x)
        s.add(a)
        s.commit()
        return out(a)
