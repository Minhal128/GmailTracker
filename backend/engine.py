"""Context + behavior + attack-chain features and the explainable score.
Pure functions: app.py loads the employee's contacts and recent events, this file decides."""
import re
from difflib import SequenceMatcher
from email.utils import parseaddr

import numpy as np

import nlp

from company import (CHAIN_WINDOW, COMPANY_DOMAIN, DEFAULT_EMPLOYEE, KNOWN_DOMAINS, NORMAL_PAYMENT, PEOPLE, PKT,
                     TESTERS, WORK_HOURS)

FEATURES = ["new_sender", "lookalike_domain", "display_name_spoof", "reply_to_mismatch", "off_hours",
            "payment_request", "bank_change", "urgency", "secrecy", "credential_request",
            "amount_above_normal", "unusual_request_for_sender", "payment_to_non_finance", "prior_events",
            "text_model"]

# Keyword lexicons give readable reasons; the trained text model (nlp.py) scores the wording as a whole.
LEXICON = {k: re.compile(v, re.I) for k, v in {
    "payment_request": r"\b(transfer|wire|payment|pay|remit|fund|invoice)s?\b",
    "bank_change": r"\b(new|updated|changed|different)\s+(bank\s+)?(account|iban|bank details)\b|\biban\b"
                   r"|\b(account|bank) details (have|has) (been )?(changed|updated)\b|\bchanged our bank\b",
    "urgency": r"\b(urgent(ly)?|asap|immediately|right away|today|within the hour|end of day)\b",
    "secrecy": r"\b(confidential|do not call|don'?t call|between us|do not tell|don'?t tell|discreet|can'?t talk)\b",
    "credential_request": r"\b(password|passcode|otp|login details|sign[- ]in|verify your account|credentials)\b",
}.items()}
AMOUNT = re.compile(r"(?:rs\.?|pkr)\s*([\d,]{3,})|([\d,]{3,})\s*(?:/-|rupees|pkr)", re.I)
HOMOGLYPHS = [("rn", "m"), ("vv", "w"), ("0", "o"), ("1", "l"), ("l", "i")]
NAMES = {name.lower(): addr for addr, (name, _) in PEOPLE.items()}

REASONS = {
    "new_sender": "Sender is outside your normal contacts",
    "lookalike_domain": "Sender domain {domain} closely resembles the known domain {lookalike_of}",
    "display_name_spoof": "The name '{display}' belongs to {spoof_of}, but this email came from a different address",
    "reply_to_mismatch": "Replies will go to a different address ({reply_to})",
    "off_hours": "Sent at an unusual time ({time} PKT)",
    "payment_request": "Asks for a payment or money transfer",
    "bank_change": "Asks to use a new or changed bank account",
    "urgency": "Uses urgent language",
    "secrecy": "Asks for secrecy or to avoid checking with anyone",
    "credential_request": "Asks for a password, login or code",
    "amount_above_normal": "Amount Rs. {amount:,} is above the normal range (Rs. {lo:,}-{hi:,})",
    "unusual_request_for_sender": "This sender has never sent you a {request_type} request before",
    "payment_to_non_finance": "Payment requests normally go to the finance manager",
    "prior_events": "Linked to {n_prior} earlier suspicious event(s)",
    "text_model": "Wording resembles the phishing/BEC emails the model learned from ({text_pct}%{text_words})",
}
LABELS = {"suspicious_login": "Suspicious login", "new_sender": "New sender", "impersonation": "Impersonation",
          "payment": "Payment request", "bank_change": "Bank-detail change", "credential": "Credential request",
          "reported": "Reported by user"}
ACTIONS = {
    "low": "No action needed.",
    "medium": "Be careful. Check the sender's address before you reply.",
    "high": "Verify the request through a separate, trusted channel before taking any action.",
    "critical": "Do not pay or share anything. Call the person on a known number and report this email.",
}


def identity(addr):
    return TESTERS.get(addr.lower(), addr.lower())


def employee_of(user):
    e = identity(user)
    return e if e in PEOPLE else DEFAULT_EMPLOYEE


def domain_of(addr):
    return addr.rpartition("@")[2]


def _norm(d):
    for a, b in HOMOGLYPHS:
        d = d.replace(a, b)
    return d


def lookalike(domain):
    if any(domain == k or domain.endswith("." + k) for k in KNOWN_DOMAINS):  # ours, or our own subdomain
        return None
    name = _norm(domain.rsplit(".", 1)[0])  # without the TLD, so company.net / company.com.pk are caught
    for k in KNOWN_DOMAINS:
        kn = _norm(k.rsplit(".", 1)[0])
        # ponytail: "contains our name" also flags e.g. mycompany.com; whitelist real partners here if that bites
        if kn in name or max(SequenceMatcher(None, name, kn).ratio(),
                             SequenceMatcher(None, _norm(domain), _norm(k)).ratio()) >= 0.85:
            return k
    return None


def amount(text):
    return max((int(v) for v in (re.sub(r"\D", "", a or b) for a, b in AMOUNT.findall(text)) if v), default=0)


def extract(mail, contacts, events, text_model):
    """mail: user, sender (raw From header), reply_to, subject, body, date (aware datetime).
    contacts: {sender address: set of request types} this employee normally receives.
    events: [(ts, entity, domain, kind)] around the email's date.
    text_model: the bundle text_model.py saved (TF-IDF + classifier).
    Returns (feature dict, info dict used for reasons and for saving events)."""
    employee = employee_of(mail["user"])
    display, raw_addr = parseaddr(mail["sender"])
    sender = identity(raw_addr)
    domain = domain_of(sender)
    reply_to = parseaddr(mail.get("reply_to") or "")[1].lower()
    text = f"{mail.get('subject', '')}\n{mail.get('body', '')}"
    hits = {k: bool(rx.search(text)) for k, rx in LEXICON.items()}
    request_type = ("credential" if hits["credential_request"] else "bank_change" if hits["bank_change"]
                    else "payment" if hits["payment_request"] else "general")
    spoof_of = next((a for n, a in NAMES.items() if n in display.lower()), None)
    local = mail["date"].astimezone(PKT)
    amt = amount(text)
    at = mail["date"]
    external = domain != COMPANY_DOMAIN
    prior = sorted(e for e in events if at - CHAIN_WINDOW <= e[0] <= at
                   and (e[1] in (employee, sender) or (external and e[2] == domain)))
    known = sender in contacts
    p_text, words = nlp.score(text_model, text)

    x = {
        "new_sender": not known,
        "lookalike_domain": lookalike(domain) is not None,
        "display_name_spoof": spoof_of is not None and spoof_of != sender,
        "reply_to_mismatch": bool(reply_to) and domain_of(identity(reply_to)) != domain,
        "off_hours": not WORK_HOURS[0] <= local.hour < WORK_HOURS[1],
        **hits,
        "amount_above_normal": amt > NORMAL_PAYMENT[1],
        "unusual_request_for_sender": known and request_type != "general" and request_type not in contacts[sender],
        "payment_to_non_finance": request_type in ("payment", "bank_change")
                                  and PEOPLE.get(employee, ("", "employee"))[1] != "finance",
        "prior_events": min(len(prior), 3),
        "text_model": p_text,
    }
    kinds = (["new_sender"] * x["new_sender"] + ["impersonation"] * (x["lookalike_domain"] or x["display_name_spoof"])
             + [request_type] * (request_type != "general"))
    info = dict(employee=employee, sender=sender, domain=domain, display=display, reply_to=reply_to,
                request_type=request_type.replace("_", "-"), kind=request_type, kinds=kinds,
                lookalike_of=lookalike(domain), spoof_of=spoof_of, time=local.strftime("%I:%M %p"),
                amount=amt, lo=NORMAL_PAYMENT[0], hi=NORMAL_PAYMENT[1], n_prior=len(prior), linked=prior,
                text_pct=round(p_text * 100), text_words=f"; key words: {', '.join(words)}" if words else "",
                chain=[LABELS[e[3]] for e in prior] + [LABELS[k] for k in kinds])
    return {k: float(v) for k, v in x.items()}, info


def vector(x):
    return np.array([[x[f] for f in FEATURES]])


def score(bundle, x, info):
    """bundle = {"model": fitted LogisticRegression, "mean": training feature means}."""
    v = vector(x)
    p = bundle["model"].predict_proba(v)[0, 1]
    s = round(p * 100)
    level = "low" if s <= 30 else "medium" if s <= 60 else "high" if s <= 80 else "critical"
    # ponytail: for a linear model coef*(x - mean) IS the SHAP value (what shap.LinearExplainer returns);
    # switch to shap.TreeExplainer if the final model is XGBoost
    phi = bundle["model"].coef_[0] * (v[0] - bundle["mean"])
    top = sorted((p_, f) for f, p_, xv in zip(FEATURES, phi, v[0]) if xv > 0 and p_ > 0)[::-1]
    chain = [c for i, c in enumerate(info["chain"]) if i == 0 or c != info["chain"][i - 1]]
    return {
        "score": s, "level": level, "action": ACTIONS[level],
        "reasons": [REASONS[f].format(**info) for _, f in top[:6]] or ["No risk signals found"],
        "chain": chain if level != "low" and len(chain) > 1 else [],
        "shap": {f: round(float(p_), 3) for f, p_ in zip(FEATURES, phi)},
    }
