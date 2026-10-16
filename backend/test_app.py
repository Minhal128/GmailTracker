"""Proposal test scenarios 1-4 (section 6, Planned Test Cases), end to end through the API.
Run: python test_app.py"""
import os
import tempfile
from pathlib import Path

os.environ["API_KEY"] = "test-key"
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
if not Path(__file__).with_name("model.joblib").exists():
    import train
    train.main()

from fastapi.testclient import TestClient  # noqa: E402

import app  # noqa: E402

c = TestClient(app.app, headers={"X-Api-Key": "test-key"})


def check(mid, sender, body, levels):
    r = c.post("/analyze", json=dict(user="tester@gmail.com", message_id=mid, sender=sender, body=body))
    assert r.status_code == 200, r.text
    j = r.json()
    print(f"{mid}: {j['level']} {j['score']}\n   reasons: {j['reasons']}")
    assert j["level"] in levels, j
    return j


check("1-normal-internal", "Bilal Hussain <bilal@company.com>",
      "Please share the meeting notes from yesterday.", {"low"})
j2 = check("2-ceo-lookalike", "Imran Sheikh <ceo@cornpany.com>",
           "Ahmed, I need you to transfer Rs. 500,000 to a new account today for a confidential deal. "
           "Do not call me, I am in a meeting.", {"high", "critical"})
assert any("cornpany.com" in t for t in j2["reasons"])
check("3-supplier-bank-change", "ABC Supplies Accounts <accounts@abc-suppiies.com>",
      "Our bank details have changed. Please send the payment for invoice #482 (Rs. 85,000) to our new "
      "account, IBAN PK36SCBL0000001123456702.", {"high", "critical"})
j4 = check("4-urgent-known-manager", "Sara Khan <finance@company.com>",
           "Urgent: please send me the signed purchase order today.", {"low", "medium"})
assert any("urgent" in t for t in j4["reasons"]), "elevated signals must still be explained"

# same email opened twice -> same stored answer
assert check("2-ceo-lookalike", "x <x@x.com>", "", {j2["level"]})["score"] == j2["score"]
# no key -> rejected
assert TestClient(app.app).post("/analyze", json={}).status_code == 401
print("all checks passed")
