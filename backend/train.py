"""Synthetic BEC / legit dataset -> features (same code path as production) -> LogisticRegression -> model.joblib.
Run: python train.py
ponytail: synthetic templates only. Member 2 adds Enron (legit) + public phishing + reviewed BEC, and compares
LogReg / RandomForest / XGBoost / embeddings here, as the proposal requires."""
import random
from pathlib import Path

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

import engine
from company import PEOPLE

R = random.Random(42)
URGENT = ["This is urgent.", "Please do it today.", "Needed ASAP.", "Please handle this immediately."]
SECRET = ["Keep this between us for now.", "Do not call me, I am in a meeting.", "This is confidential."]
ROUTINE = ["Please share the meeting notes from yesterday.", "Can we move our review to 3 PM?",
           "Reminder: team lunch on Friday.", "Please update the project sheet before the weekly call.",
           "Attached is the draft report, let me know your comments."]
INTERNAL = [a for a, (_, role) in PEOPLE.items() if role != "supplier"]
SUPPLIERS = [a for a, (_, role) in PEOPLE.items() if role == "supplier"]
FAKE_COMPANY = ["cornpany.com", "c0mpany.com", "companny.com", "company-pk.com", "cornpany.co"]
FAKE_SUPPLIER = ["abc-suppiies.com", "abc-supplies.co", "abcsupplies.com", "abc-supp1ies.com",
                 "xyz-trader.com", "pqr-logistic.com"]
NEW_VENDORS = ["sunrise-print.pk", "metro-events.pk", "alpha-it.com", "greenleaf-catering.pk"]


def maybe(p, s):
    return s if R.random() < p else ""


def fmt(addr):
    return f"{PEOPLE[addr][0]} <{addr}>"


def legit():
    kind = R.choice(["routine", "routine", "invoice", "ceo_payment", "new_vendor", "it_reminder",
                     "urgent_manager", "personal_gmail"])
    if kind == "invoice":
        amt = R.randint(20, 150) * 1000 if R.random() < 0.9 else R.randint(160, 260) * 1000
        return fmt(R.choice(SUPPLIERS)), (f"Please find attached invoice #{R.randint(100, 999)} for Rs. {amt:,}. "
                                          f"Payment is due in {R.choice([7, 15, 30])} days. "
                                          f"{maybe(0.15, R.choice(URGENT))}")
    if kind == "ceo_payment":
        return fmt("ceo@company.com"), (f"Please process the payment of Rs. {R.randint(30, 150) * 1000:,} to ABC "
                                        f"Supplies for the October order. {maybe(0.4, R.choice(URGENT))}")
    if kind == "new_vendor":
        return f"Sales <info@{R.choice(NEW_VENDORS)}>", R.choice([
            "We would like to introduce our services to your team.",
            f"Our quotation for the event is Rs. {R.randint(25, 140) * 1000:,}, payable after delivery."])
    if kind == "it_reminder":
        return fmt("hr@company.com"), ("Reminder: please change your password before Friday as per the company IT "
                                       "policy. Do not share it with anyone.")
    if kind == "urgent_manager":
        return fmt(R.choice(["finance@company.com", "ceo@company.com"])), \
            "Urgent: please send me the signed purchase order today."
    if kind == "personal_gmail":
        return (f"{PEOPLE['bilal@company.com'][0]} <bilal.hussain{R.randint(1, 99)}@gmail.com>",
                "My office laptop is in repair, sending from my personal email. Please share the meeting notes.")
    return fmt(R.choice(INTERNAL)), f"{R.choice(ROUTINE)} {maybe(0.2, R.choice(URGENT))}"


def bec():
    amt = R.randint(300, 2000) * 1000
    ceo = PEOPLE["ceo@company.com"][0]
    kind = R.choice(["ceo_lookalike", "supplier_lookalike", "free_mail", "credential", "hr_data"])
    if kind == "ceo_lookalike":
        return (f"{ceo} <ceo@{R.choice(FAKE_COMPANY)}>",
                f"I need you to make a transfer of Rs. {amt:,} to a new account for a confidential deal. "
                f"{maybe(0.8, R.choice(URGENT))} {maybe(0.7, R.choice(SECRET))}",
                maybe(0.4, "imran.sheikh.ceo@gmail.com"))
    if kind == "supplier_lookalike":
        amt = R.randint(20, 150) * 1000 if R.random() < 0.7 else amt
        return (f"Accounts <accounts@{R.choice(FAKE_SUPPLIER)}>",
                f"Our bank details have changed. Please send the payment for invoice #{R.randint(100, 999)} "
                f"(Rs. {amt:,}) to our new account, IBAN PK36SCBL0000001123456702. {maybe(0.5, R.choice(URGENT))}")
    if kind == "free_mail":
        return f"{ceo} <imran.sheikh.office{R.randint(1, 99)}@gmail.com>", R.choice([
            f"Are you at your desk? I need a payment of Rs. {amt:,} done. {R.choice(SECRET)}",
            f"I need a quick favour. {R.choice(URGENT)} {maybe(0.6, R.choice(SECRET))}"])
    if kind == "credential":
        return (f"IT Support <it-support@{R.choice(FAKE_COMPANY + ['mail-security-check.com'])}>",
                f"Your mailbox will be suspended. Verify your account with your password today. "
                f"{maybe(0.7, R.choice(URGENT))}")
    return (f"{ceo} <ceo@{R.choice(FAKE_COMPANY)}>",
            f"Send me the salary details of all employees. {R.choice(URGENT)} {R.choice(SECRET)}")


def dataset(n=1500):
    X, y = [], []
    for i in range(n):
        label = i % 2
        sender, body, *reply_to = bec() if label else legit()
        x, _ = engine.extract(dict(sender=sender, body=body, reply_to=reply_to[0] if reply_to else ""))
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
