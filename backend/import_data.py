"""One-time bulk import of user-provided transactions."""
import os
import sys
from pathlib import Path
from datetime import datetime
sys.path.insert(0, str(Path(__file__).parent))
from dotenv import load_dotenv
from pymongo import MongoClient
import uuid

load_dotenv(Path(__file__).parent / ".env")
client = MongoClient(os.environ["MONGO_URL"])
db = client[os.environ["DB_NAME"]]

# Categories needed
needed_categories = [
    {"name": "Donation (Cash)", "type": "income", "color": "#1F4E3D"},
    {"name": "Employee Salary", "type": "expense", "color": "#D26A59"},
    {"name": "Office Rent", "type": "expense", "color": "#E8B253"},
    {"name": "Utilities (Electricity, Internet, etc.)", "type": "expense", "color": "#829399"},
    {"name": "Miscellaneous Expense", "type": "expense", "color": "#C5A880"},
    {"name": "Furniture/Assets", "type": "expense", "color": "#7A5E48"},
]

def now_iso():
    return datetime.utcnow().isoformat() + "+00:00"

# Upsert categories
for c in needed_categories:
    existing = db.categories.find_one({"name": c["name"]})
    if not existing:
        db.categories.insert_one({
            "id": str(uuid.uuid4()),
            "name": c["name"],
            "type": c["type"],
            "icon": "circle",
            "color": c["color"],
            "is_default": False,
            "created_at": now_iso(),
        })
        print(f"created category: {c['name']}")
    else:
        print(f"exists category: {c['name']}")

def to_iso(dmy):
    d, m, y = dmy.split("/")
    return f"{y}-{m.zfill(2)}-{d.zfill(2)}"

# (date_dmy, type, amount, category, note)
data = [
    ("26/01/2026", "income", 600000, "Donation (Cash)", "Hrishikesh prabhu gave donation cash to me on different dates 200000 + 400000"),
    ("10/02/2026", "expense", 35000, "Employee Salary", "Devang dave payment"),
    ("03/02/2026", "expense", 30000, "Office Rent", "Up to April"),
    ("31/01/2026", "expense", 70000, "Employee Salary", "Tanmay editor payment"),
    ("11/02/2026", "expense", 3500, "Utilities (Electricity, Internet, etc.)", "Electricity bill"),
    ("12/02/2026", "expense", 5000, "Miscellaneous Expense", "During vyas puja, loundry, taxi"),
    ("16/02/2026", "expense", 1500, "Miscellaneous Expense", "Karuna Prabhu for papers"),
    ("05/02/2026", "expense", 1500, "Miscellaneous Expense", "Karuna for papers"),
    ("01/03/2026", "expense", 1500, "Miscellaneous Expense", "1500 to karuna for paper work"),
    ("02/03/2026", "expense", 35000, "Miscellaneous Expense", "Tanmay"),
    ("04/03/2026", "expense", 35000, "Employee Salary", "TanmayBharaiEditor"),
    ("04/03/2026", "expense", 35000, "Employee Salary", "Devang test"),
    ("09/03/2026", "expense", 5000, "Miscellaneous Expense", "For printer"),
    ("09/03/2026", "expense", 2700, "Utilities (Electricity, Internet, etc.)", "Electricity and maintenance 23c"),
    ("10/03/2026", "expense", 70000, "Miscellaneous Expense", "Flight Hrishikesh prabhu"),
    ("13/03/2026", "expense", 1466, "Miscellaneous Expense", "Amazone parcel gopinath Mataji"),
    ("19/03/2026", "expense", 3600, "Miscellaneous Expense", "Mobile recharge"),
    ("25/03/2026", "expense", 24000, "Furniture/Assets", "Mobile phone delhi"),
    ("25/03/2026", "expense", 2500, "Miscellaneous Expense", "Blinkit"),
    ("23/03/2026", "expense", 11262, "Utilities (Electricity, Internet, etc.)", "Hrishikesh prabhu payment"),
    ("25/03/2026", "expense", 2000, "Miscellaneous Expense", "Hotel Delhi"),
    ("25/03/2026", "expense", 10000, "Utilities (Electricity, Internet, etc.)", "Cursor AI for 5 months bill"),
    ("25/03/2026", "expense", 35000, "Miscellaneous Expense", "Devang bill"),
    ("25/03/2026", "expense", 35000, "Employee Salary", "Devang"),
    ("26/03/2026", "expense", 2000, "Miscellaneous Expense", "Karuna"),
    ("27/03/2026", "expense", 31500, "Miscellaneous Expense", "Trust maintenance yearly"),
    ("27/03/2026", "expense", 15000, "Miscellaneous Expense", "Bhandara for social activity record"),
    ("31/03/2026", "expense", 4500, "Miscellaneous Expense", "Gwalior to mayapur"),
    ("03/04/2026", "expense", 15000, "Employee Salary", "Karuna prabhu march salary"),
    ("07/04/2026", "expense", 3000, "Miscellaneous Expense", "Eletricity and Maintainece foe the month march 23c"),
    ("02/03/2026", "expense", 4699, "Utilities (Electricity, Internet, etc.)", "Key cdn"),
    ("14/04/2026", "expense", 2198, "Utilities (Electricity, Internet, etc.)", "Cursor ai tool"),
    ("20/04/2026", "expense", 5000, "Miscellaneous Expense", "scooty on rent foe karuna"),
    ("22/04/2026", "expense", 1000, "Miscellaneous Expense", "For lunch ashray prabhu"),
    ("22/04/2026", "expense", 3000, "Miscellaneous Expense", "Vaishnav rqj bhog for ashray"),
    ("23/04/2026", "expense", 5000, "Miscellaneous Expense", "Subscription higgsfield"),
    ("23/04/2026", "expense", 4000, "Miscellaneous Expense", "Payment google adsens"),
    ("23/04/2026", "expense", 5163, "Miscellaneous Expense", "Higgsfield"),
    ("25/04/2026", "expense", 4000, "Miscellaneous Expense", "Google ads"),
    ("25/04/2026", "expense", 100000, "Miscellaneous Expense", "For google ads"),
    ("25/04/2026", "expense", 7000, "Utilities (Electricity, Internet, etc.)", "Ac fitting charges"),
    ("25/04/2026", "expense", 7000, "Utilities (Electricity, Internet, etc.)", "Ac fitting"),
    ("27/04/2026", "expense", 15260, "Miscellaneous Expense", "Facebook insta ad"),
]

inserted = 0
for dmy, t, amt, cat, note in data:
    doc = {
        "id": str(uuid.uuid4()),
        "type": t,
        "amount": float(amt),
        "category": cat,
        "note": note,
        "date": to_iso(dmy),
        "created_at": now_iso(),
    }
    db.transactions.insert_one(doc)
    inserted += 1

print(f"\nInserted {inserted} transactions.")
print(f"Total transactions in DB: {db.transactions.count_documents({})}")
