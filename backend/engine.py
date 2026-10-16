"""Context + content features and the explainable score. Pure functions: app.py only stores the result."""
import re
from difflib import SequenceMatcher
from email.utils import parseaddr

import numpy as np

from company import KNOWN_DOMAINS, NORMAL_PAYMENT, PEOPLE, TESTERS

FEATURES = ["new_sender", "lookalike_domain", "display_name_spoof", "reply_to_mismatch",
            "payment_request", "bank_change", "urgency", "secrecy", "credential_request", "amount_above_normal"]

# ponytail: keyword lexicons are the v1 NLP layer; swap in a trained text model (TF-IDF/embeddings) later
LEXICON = {k: re.compile(v, re.I) for k, v in {
    "payment_request": r"\b(transfer|wire|payment|pay|remit|funds|invoice)\b",
    "bank_change": r"\b(new|updated|changed|different)\s+(bank\s+)?(account|iban|bank details)\b|\biban\b",
    "urgency": r"\b(urgent(ly)?|asap|immediately|right away|today|within the hour|end of day)\b",
    "secrecy": r"\b(confidential|do not call|don'?t call|between us|do not tell|don'?t tell|discreet|can'?t talk)\b",
    "credential_request": r"\b(password|passcode|otp|login details|sign[- ]in|verify your account|credentials)\b",
}.items()}
AMOUNT = re.compile(r"(?:rs\.?|pkr)\s*([\d,]{3,})|([\d,]{3,})\s*(?:/-|rupees|pkr)", re.I)
HOMOGLYPHS = [("rn", "m"), ("vv", "w"), ("0", "o"), ("1", "l"), ("l", "i")]
NAMES = {name.lower(): addr for addr, (name, _) in PEOPLE.items()}

REASONS = {
    "new_sender": "Sender is not a known company contact",
    "lookalike_domain": "Sender domain {domain} closely resembles the known domain {lookalike_of}",
    "display_name_spoof": "The name '{display}' belongs to {spoof_of}, but this email came from a different address",
    "reply_to_mismatch": "Replies will go to a different address ({reply_to})",
    "payment_request": "Asks for a payment or money transfer",
    "bank_change": "Asks to use a new or changed bank account",
    "urgency": "Uses urgent language",
    "secrecy": "Asks for secrecy or to avoid checking with anyone",
    "credential_request": "Asks for a password, login or code",
    "amount_above_normal": "Amount Rs. {amount:,} is above the normal range (Rs. {lo:,}-{hi:,})",
}
ACTIONS = {
    "low": "No action needed.",
    "medium": "Be careful. Check the sender's address before you reply.",
    "high": "Verify the request through a separate, trusted channel before taking any action.",
    "critical": "Do not pay or share anything. Call the person on a known number to confirm.",
}


def identity(addr):
    return TESTERS.get(addr.lower(), addr.lower())


def domain_of(addr):
    return addr.rpartition("@")[2]


def _norm(d):
    for a, b in HOMOGLYPHS:
        d = d.replace(a, b)
    return d


def lookalike(domain):
    if domain in KNOWN_DOMAINS:
        return None
    return next((k for k in KNOWN_DOMAINS if SequenceMatcher(None, _norm(domain), _norm(k)).ratio() >= 0.85), None)


def amount(text):
    return max((int(v) for v in (re.sub(r"\D", "", a or b) for a, b in AMOUNT.findall(text)) if v), default=0)


def extract(mail):
    """mail: sender (raw From header), reply_to, subject, body.
    Returns (feature dict, info dict used to fill in the reasons)."""
    display, raw_addr = parseaddr(mail["sender"])
    sender = identity(raw_addr)
    domain = domain_of(sender)
    reply_to = parseaddr(mail.get("reply_to") or "")[1].lower()
    text = f"{mail.get('subject', '')}\n{mail.get('body', '')}"
    spoof_of = next((a for n, a in NAMES.items() if n in display.lower()), None)
    amt = amount(text)
    x = {
        # ponytail: "known" = in the company directory; a learned per-employee contact list replaces this later
        "new_sender": sender not in PEOPLE,
        "lookalike_domain": lookalike(domain) is not None,
        "display_name_spoof": spoof_of is not None and spoof_of != sender,
        "reply_to_mismatch": bool(reply_to) and domain_of(identity(reply_to)) != domain,
        **{k: bool(rx.search(text)) for k, rx in LEXICON.items()},
        "amount_above_normal": amt > NORMAL_PAYMENT[1],
    }
    info = dict(sender=sender, domain=domain, display=display, reply_to=reply_to, lookalike_of=lookalike(domain),
                spoof_of=spoof_of, amount=amt, lo=NORMAL_PAYMENT[0], hi=NORMAL_PAYMENT[1])
    return {k: float(v) for k, v in x.items()}, info


def vector(x):
    return np.array([[x[f] for f in FEATURES]])


def score(bundle, x, info):
    """bundle = {"model": fitted LogisticRegression, "mean": training feature means}."""
    v = vector(x)
    s = round(bundle["model"].predict_proba(v)[0, 1] * 100)
    level = "low" if s <= 30 else "medium" if s <= 60 else "high" if s <= 80 else "critical"
    # ponytail: for a linear model coef*(x - mean) IS the SHAP value (what shap.LinearExplainer returns);
    # switch to shap.TreeExplainer if the final model is XGBoost
    phi = bundle["model"].coef_[0] * (v[0] - bundle["mean"])
    top = sorted((p, f) for f, p, xv in zip(FEATURES, phi, v[0]) if xv > 0 and p > 0)[::-1]
    return {
        "score": s, "level": level, "action": ACTIONS[level],
        "reasons": [REASONS[f].format(**info) for _, f in top[:6]] or ["No risk signals found"],
        "shap": {f: round(float(p), 3) for f, p in zip(FEATURES, phi)},
    }
