"""The proposal's 5 evaluation scenarios (section 6, Planned Test Cases), end to end through the API.
Run: python test_app.py"""
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

os.environ["API_KEY"] = "test-key"
os.environ["ADMIN_PASSWORD"] = "test-admin"
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
assert Path(__file__).with_name("text_model.joblib").exists(), "run text_model.py first (needs the datasets)"
if not Path(__file__).with_name("model.joblib").exists():
    import train
    train.main()

from fastapi.testclient import TestClient  # noqa: E402

import app  # noqa: E402
import seed  # noqa: E402
from company import PKT  # noqa: E402

seed.seed()
c = TestClient(app.app, headers={"X-Api-Key": "test-key"})
day = datetime.now(PKT) - timedelta(days=1)


def check(mid, sender, body, hour, levels):
    date = day.replace(hour=hour, minute=15, second=0, microsecond=0).isoformat()
    r = c.post("/analyze", json=dict(user="tester@gmail.com", message_id=mid, sender=sender, body=body, date=date))
    assert r.status_code == 200, r.text
    j = r.json()
    print(f"{mid}: {j['level']} {j['score']}\n   reasons: {j['reasons']}\n   chain: {j['chain']}")
    assert j["level"] in levels, j
    return j


check("1-normal-internal", "Bilal Hussain <bilal@company.com>",
      "Please share the meeting notes from yesterday.", 11, {"low"})
j2 = check("2-ceo-lookalike", "Imran Sheikh <ceo@cornpany.com>",
           "Ahmed, I need you to transfer Rs. 500,000 to a new account today for a confidential deal. "
           "Do not call me, I am in a meeting.", 2, {"high", "critical"})
assert any("cornpany.com" in t for t in j2["reasons"]) and "Impersonation" in j2["chain"]
check("3-supplier-bank-change", "ABC Supplies Accounts <accounts@abc-suppiies.com>",
      "Our bank details have changed. Please send the payment for invoice #482 (Rs. 85,000) to our new "
      "account, IBAN PK36SCBL0000001123456702.", 11, {"high", "critical"})
j4 = check("4-urgent-known-manager", "Sara Khan <finance@company.com>",
           "Urgent: please send me the signed purchase order today.", 15, {"low", "medium"})
assert any("urgent" in t for t in j4["reasons"]), "elevated signals must still be explained"
j5 = check("5-compromised-ceo", "Imran Sheikh <ceo@company.com>",
           "Please transfer Rs. 750,000 to our new account today. Keep this between us for now.", 22,
           {"high", "critical"})
assert j5["chain"][0] == "Suspicious login", j5["chain"]

# same email opened twice -> same stored answer
assert check("2-ceo-lookalike", "x <x@x.com>", "", 12, {j2["level"]})["score"] == j2["score"]
# report + alerts
assert c.post("/report", json=dict(user="tester@gmail.com", message_id="1-normal-internal")).json() == {"ok": True}
ids = {a["id"] for a in c.get("/alerts").json()}
assert len(ids) == 4, ids  # 2, 3, 5 (high/critical) + 1 (reported)
# no key -> rejected
assert TestClient(app.app).post("/report", json={}).status_code == 401
# admin dashboard: locked without the password, shows both chains with it
assert TestClient(app.app).get("/dashboard").status_code == 401
assert c.get("/dashboard", auth=("admin", "wrong")).status_code == 401
assert c.get("/dashboard", auth=("admin", "test-admin")).status_code == 200
d = c.get("/admin/data", auth=("admin", "test-admin")).json()
chains = {ch["key"]: ch["steps"] for ch in d["chains"]}
assert chains["ceo@company.com"][0] == "Suspicious login" and "cornpany.com" in chains, chains
assert d["counts"].get("critical", 0) + d["counts"].get("high", 0) == 3, d["counts"]
print("all checks passed")
