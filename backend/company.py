"""Fictional company used for testing (client answers, 2026-10-16). Edit freely."""
from datetime import timedelta, timezone

COMPANY_DOMAIN = "company.com"
SUPPLIER_DOMAINS = {"abc-supplies.com": "ABC", "xyz-traders.com": "XYZ", "pqr-logistics.com": "PQR"}
KNOWN_DOMAINS = [COMPANY_DOMAIN, *SUPPLIER_DOMAINS]

# fictional address -> (display name, role)
PEOPLE = {
    "ceo@company.com": ("Imran Sheikh", "ceo"),
    "finance@company.com": ("Sara Khan", "finance"),
    "hr@company.com": ("Ayesha Malik", "hr"),
    "ahmed@company.com": ("Ahmed Raza", "employee"),
    "bilal@company.com": ("Bilal Hussain", "employee"),
    "accounts@abc-supplies.com": ("ABC Supplies Accounts", "supplier"),
    "billing@xyz-traders.com": ("XYZ Traders Billing", "supplier"),
    "invoices@pqr-logistics.com": ("PQR Logistics", "supplier"),
}

# Demo baseline: employee -> {sender: request types they normally send}. Loaded by seed.py, used by train.py.
BASELINE = {
    "ahmed@company.com": {"ceo@company.com": ["general"], "finance@company.com": ["general", "payment"],
                          "hr@company.com": ["general"], "bilal@company.com": ["general"],
                          "accounts@abc-supplies.com": ["payment"], "billing@xyz-traders.com": ["payment"]},
    "finance@company.com": {"ceo@company.com": ["general", "payment"], "ahmed@company.com": ["general"],
                            "accounts@abc-supplies.com": ["general", "payment"],
                            "billing@xyz-traders.com": ["payment"], "invoices@pqr-logistics.com": ["payment"]},
    "hr@company.com": {"ceo@company.com": ["general"], "ahmed@company.com": ["general"],
                       "bilal@company.com": ["general"], "finance@company.com": ["general"]},
    "bilal@company.com": {"ahmed@company.com": ["general"], "hr@company.com": ["general"],
                          "ceo@company.com": ["general"]},
}

# Real @gmail.com test account -> the fictional person it plays. Fill in your testers.
# The attacker account is deliberately NOT listed, so it stays an unknown sender.
TESTERS = {
    # "yourteam.ahmed@gmail.com": "ahmed@company.com",
    # "yourteam.ceo@gmail.com": "ceo@company.com",
}
# ponytail: any unlisted Gmail user (e.g. a classmate in the usability survey) plays Ahmed.
DEFAULT_EMPLOYEE = "ahmed@company.com"

PKT = timezone(timedelta(hours=5))  # ponytail: Pakistan has no DST, so a fixed offset is exact
WORK_HOURS = (9, 17)  # 9 AM-5 PM PKT
NORMAL_PAYMENT = (20_000, 150_000)  # Rs., normal supplier payment range (assumption)
CHAIN_WINDOW = timedelta(days=7)  # events this close before an email are linked into its attack chain
