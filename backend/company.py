"""Fictional company used for testing (client answers, 2026-10-16). Edit freely."""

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

# Real @gmail.com test account -> the fictional person it plays. Fill in your testers.
# The attacker account is deliberately NOT listed, so it stays an unknown sender.
TESTERS = {
    # "yourteam.ahmed@gmail.com": "ahmed@company.com",
    # "yourteam.ceo@gmail.com": "ceo@company.com",
}

NORMAL_PAYMENT = (20_000, 150_000)  # Rs., normal supplier payment range (assumption)
