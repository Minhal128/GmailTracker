"""Text (NLP) layer: one cleaning function for training and production, plus the text model's score + top words."""
import re
from pathlib import Path

import numpy as np
import xgboost

PATH = Path(__file__).with_name("text_model.joblib")
SHOW = {"url": "a link", "email": "an email address"}  # placeholders clean() puts in
# Corpus / mailbox-owner names leak the label (Enron = legit, Nazario's own inbox = phishing), so mask them.
LEAKS = re.compile(r"enron|jose|monkey|nazario|\b(?:ect|hou)\b", re.I)  # substrings too: "joseThe", "Monkey_Doc"


def clean(text):
    text = re.split(r"-{2,}\s*(?:original message|forwarded by)", text, maxsplit=1, flags=re.I)[0]  # drop old thread
    text = re.sub(r"https?://\S+|www\.\S+", " URL ", text)
    text = re.sub(r"\S+@\S+", " EMAIL ", text)
    text = LEAKS.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()[:5000]


def score(bundle, text):
    """-> (probability the wording is phishing/BEC, up to 3 words that pushed it up the most)."""
    v = bundle["vec"].transform([clean(text)])
    m = bundle["model"]
    p = float(m.predict_proba(v)[0, 1])
    if hasattr(m, "coef_"):  # Logistic Regression: coef * tf-idf is each word's exact contribution
        w = v.multiply(m.coef_[0]).toarray()[0]
    elif hasattr(m, "feature_log_prob_"):  # Naive Bayes: per-word log-likelihood ratio
        w = v.multiply(m.feature_log_prob_[1] - m.feature_log_prob_[0]).toarray()[0]
    elif hasattr(m, "get_booster"):  # XGBoost: its built-in TreeSHAP values
        w = m.get_booster().predict(xgboost.DMatrix(v), pred_contribs=True)[0, :-1]
    else:  # Random Forest: no cheap exact per-email attribution
        return p, []
    return p, [SHOW.get(bundle["words"][i], bundle["words"][i]) for i in np.argsort(w)[::-1][:3] if w[i] > 0]
