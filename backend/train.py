"""Risk model: synthetic company scenarios -> all features (same code path as production, including the
text model's score) -> LogisticRegression -> model.joblib. Run after text_model.py: python train.py
The text model learns wording from real corpora; this model learns how much each signal adds to the risk."""
import random
from datetime import datetime, timedelta
from pathlib import Path

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

import engine
import nlp
from company import BASELINE, PEOPLE, PKT

R = random.Random(42)
BASE = datetime(2026, 10, 1, tzinfo=PKT)
URGENT = ["This is urgent.", "Please do it today.", "Needed ASAP.", "Please handle this immediately."]
SECRET = ["Keep this between us for now.", "Do not call me, I am in a meeting.", "This is confidential."]
ROUTINE = ["Please share the meeting notes from yesterday.", "Can we move our review to 3 PM?",
           "Reminder: team lunch on Friday.", "Please update the project sheet before the weekly call.",
           "Attached is the draft report, let me know your comments."]
FAKE_COMPANY = ["cornpany.com", "c0mpany.com", "companny.com", "company-pk.com", "cornpany.co"]
FAKE_SUPPLIER = ["abc-suppiies.com", "abc-supplies.co", "abcsupplies.com", "abc-supp1ies.com",
                 "xyz-trader.com", "pqr-logistic.com"]
NEW_VENDORS = ["sunrise-print.pk", "metro-events.pk", "alpha-it.com", "greenleaf-catering.pk"]
BEC_KINDS = ["ceo_lookalike", "supplier_lookalike", "free_mail", "compromised", "vendor_bank_change", "credential",
             "hr_data"]


def when(off_p):
    h = R.choice([0, 1, 2, 3, 5, 6, 7, 18, 19, 21, 22, 23]) if R.random() < off_p else R.randint(9, 16)
    return BASE + timedelta(days=R.randint(0, 25), hours=h, minutes=R.randint(0, 59))


def maybe(p, s):
    return s if R.random() < p else ""


def mail(to, sender, body, off_p, reply_to=""):
    return dict(user=to, sender=sender, reply_to=reply_to, subject="", body=body, date=when(off_p))


def fmt(addr):
    return f"{PEOPLE[addr][0]} <{addr}>"


def legit():
    to = R.choice(list(BASELINE))
    kind = R.choice(["routine", "routine", "invoice", "ceo_payment", "new_vendor", "it_reminder",
                     "urgent_manager", "personal_gmail"])
    if kind == "invoice" and to in ("ahmed@company.com", "finance@company.com"):
        s = R.choice([s for s, t in BASELINE[to].items() if "payment" in t and "@company" not in s])
        amt = R.randint(20, 150) * 1000 if R.random() < 0.9 else R.randint(160, 260) * 1000
        return mail(to, fmt(s), f"Please find attached invoice #{R.randint(100, 999)} for Rs. {amt:,}. "
                    f"Payment is due in {R.choice([7, 15, 30])} days. {maybe(0.15, R.choice(URGENT))}", 0.05), []
    if kind == "ceo_payment":
        return mail("finance@company.com", fmt("ceo@company.com"),
                    f"Please process the payment of Rs. {R.randint(30, 150) * 1000:,} to ABC Supplies for the "
                    f"October order. {maybe(0.4, R.choice(URGENT))}", 0.2), []
    if kind == "new_vendor":
        v = R.choice(NEW_VENDORS)
        return mail(to, f"Sales <info@{v}>", R.choice([
            "We would like to introduce our services to your team.",
            f"Our quotation for the event is Rs. {R.randint(25, 140) * 1000:,}, payable after delivery."]), 0.1), []
    if kind == "it_reminder":
        return mail(to, fmt("hr@company.com"), "Reminder: please change your password before Friday as per the "
                    "company IT policy. Do not share it with anyone.", 0.05), []
    if kind == "urgent_manager" and to != "finance@company.com":
        return mail(to, fmt(R.choice(["finance@company.com", "ceo@company.com"])),
                    f"Urgent: please send me the signed purchase order today. {maybe(0.3, 'Thanks.')}", 0.3), []
    if kind == "personal_gmail":
        name = PEOPLE["bilal@company.com"][0]
        return mail(to, f"{name} <bilal.hussain{R.randint(1, 99)}@gmail.com>",
                    "My office laptop is in repair, sending from my personal email. Please share the meeting "
                    "notes.", 0.3), []
    s = R.choice(list(BASELINE[to]))
    # ponytail: 5% false-alarm logins so "linked event" alone is not proof
    events = [(BASE, s, engine.domain_of(s), "suspicious_login")] if R.random() < 0.05 else []
    return mail(to, fmt(s), f"{R.choice(ROUTINE)} {maybe(0.2, R.choice(URGENT))}", 0.15), events


def bec(kind=None):
    to = R.choice(["ahmed@company.com", "ahmed@company.com", "finance@company.com", "bilal@company.com"])
    amt = R.randint(300, 2000) * 1000
    kind = kind or R.choice(BEC_KINDS)
    ceo = PEOPLE["ceo@company.com"][0]
    if kind == "ceo_lookalike":
        d = R.choice(FAKE_COMPANY)
        return mail(to, f"{ceo} <ceo@{d}>", f"I need you to make a transfer of Rs. {amt:,} to a new account "
                    f"for a confidential deal. {maybe(0.8, R.choice(URGENT))} {maybe(0.7, R.choice(SECRET))}",
                    0.5, reply_to=maybe(0.4, "imran.sheikh.ceo@gmail.com")), []
    if kind == "supplier_lookalike":
        d = R.choice(FAKE_SUPPLIER)
        amt = R.randint(20, 150) * 1000 if R.random() < 0.7 else amt
        return mail(to, f"Accounts <accounts@{d}>", f"Our bank details have changed. Please send the payment for "
                    f"invoice #{R.randint(100, 999)} (Rs. {amt:,}) to our new account, IBAN PK36SCBL000000112345"
                    f"6702. {maybe(0.5, R.choice(URGENT))}", 0.1), []
    if kind == "free_mail":
        return mail(to, f"{ceo} <imran.sheikh.office{R.randint(1, 99)}@gmail.com>", R.choice([
            f"Are you at your desk? I need a payment of Rs. {amt:,} done. {R.choice(SECRET)}",
            f"I need a quick favour. {R.choice(URGENT)} {maybe(0.6, R.choice(SECRET))}"]), 0.4), []
    if kind == "vendor_bank_change":  # real supplier mailbox taken over: calm wording, normal amount, no urgency
        s = R.choice([a for a, (_, role) in PEOPLE.items() if role == "supplier"])
        n, small = R.randint(100, 999), R.randint(20, 150) * 1000
        return mail(R.choice(["ahmed@company.com", "finance@company.com"]), fmt(s), R.choice([
            f"Please note our new bank account for future payments: IBAN PK36MEZN000000{R.randint(10**9, 10**10)}. "
            "Kindly update your records.",
            f"We have changed our bank. From this month please send the payment for invoice #{n} (Rs. {small:,}) "
            "to the account below.",
            f"Our account details have been updated. Please use the attached details for invoice #{n}."]), 0.1), []
    if kind == "compromised":
        s = R.choice(["ceo@company.com", "accounts@abc-supplies.com"])
        ago = timedelta(days=R.randint(1, 6))
        m = mail(to, fmt(s), f"Please transfer Rs. {amt:,} to our new account today. {maybe(0.5, R.choice(SECRET))}",
                 0.4)
        events = [(m["date"] - ago, s, engine.domain_of(s), "suspicious_login")] if R.random() < 0.8 else []
        return m, events
    if kind == "credential":
        d = R.choice(FAKE_COMPANY + ["mail-security-check.com"])
        return mail(to, f"IT Support <it-support@{d}>", "Your mailbox will be suspended. Verify your account "
                    f"with your password today. {maybe(0.7, R.choice(URGENT))}", 0.3), []
    return mail("hr@company.com", f"{ceo} <ceo@{R.choice(FAKE_COMPANY)}>",
                f"Send me the salary details of all employees. {R.choice(URGENT)} {R.choice(SECRET)}", 0.4), []


def dataset(n=1500):
    text = joblib.load(nlp.PATH)
    X, y = [], []
    for i in range(n):
        label = i % 2
        m, events = bec() if label else legit()
        contacts = {s: set(t) for s, t in BASELINE.get(m["user"], {}).items()}
        x, _ = engine.extract(m, contacts, events, text)
        X.append([x[f] for f in engine.FEATURES])
        y.append(label)
    return X, y


def main():
    X, y = dataset()
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.25, stratify=y, random_state=42)
    model = LogisticRegression(max_iter=1000).fit(Xtr, ytr)
    pred = model.predict(Xte)
    print(classification_report(yte, pred, target_names=["legit", "bec"], digits=3))
    print("confusion matrix [[TN FP] [FN TP]]:\n", confusion_matrix(yte, pred))
    for f, c in sorted(zip(engine.FEATURES, model.coef_[0]), key=lambda t: -t[1]):
        print(f"  {c:+.2f}  {f}")
    joblib.dump({"model": model, "mean": np.mean(Xtr, axis=0), "features": engine.FEATURES},
                Path(__file__).with_name("model.joblib"))


if __name__ == "__main__":
    main()
