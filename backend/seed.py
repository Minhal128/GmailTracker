"""Reset the database and load the demo: the employee baseline + simulated suspicious logins.
Run before every demo: python seed.py   (wipes all saved analyses, alerts and events)"""
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app import Base, Contact, Event, db, naive_utc
from company import BASELINE


def seed(login_days_ago=2):
    Base.metadata.drop_all(db)
    Base.metadata.create_all(db)
    with Session(db) as s:
        s.add_all(Contact(employee=e, sender=snd, request_type=t, n=5)
                  for e, senders in BASELINE.items() for snd, types in senders.items() for t in types)
        # ponytail: normal Gmail has no login logs (that needs the Workspace Admin SDK), so the
        # compromised-account scenario uses this simulated event on the CEO's account
        s.add(Event(ts=naive_utc(datetime.now(timezone.utc) - timedelta(days=login_days_ago)),
                    employee="ceo@company.com", entity="ceo@company.com", domain="company.com",
                    kind="suspicious_login"))
        s.commit()


if __name__ == "__main__":
    seed()
    print("seeded")
