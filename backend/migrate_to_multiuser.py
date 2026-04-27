"""One-time migration: assign existing transactions/budgets/goals/custom-categories
to a 'Default' company under the seeded admin."""
import os
import sys
import uuid
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(Path(__file__).parent / ".env")
client = MongoClient(os.environ["MONGO_URL"])
db = client[os.environ["DB_NAME"]]


def now_iso():
    return datetime.utcnow().isoformat() + "+00:00"


def main():
    admin = db.users.find_one({"role": "admin"})
    if not admin:
        print("No admin found. Backend startup must seed admin first.")
        sys.exit(1)

    default = db.companies.find_one({"name": "Default"})
    if not default:
        default = {"id": str(uuid.uuid4()), "name": "Default", "created_at": now_iso()}
        db.companies.insert_one(default)
        print(f"Created Default company {default['id']}")
    else:
        print(f"Default company exists {default['id']}")

    # Add admin as member
    existing_member = db.company_members.find_one({"company_id": default["id"], "user_id": admin["id"]})
    if not existing_member:
        db.company_members.insert_one({
            "id": str(uuid.uuid4()),
            "company_id": default["id"],
            "user_id": admin["id"],
            "joined_at": now_iso(),
        })
        print("Added admin to Default company")

    # Patch transactions
    res = db.transactions.update_many(
        {"company_id": {"$exists": False}},
        {"$set": {"company_id": default["id"], "created_by": admin["id"]}},
    )
    print(f"Patched {res.modified_count} transactions")

    res = db.budgets.update_many(
        {"company_id": {"$exists": False}},
        {"$set": {"company_id": default["id"]}},
    )
    print(f"Patched {res.modified_count} budgets")

    res = db.goals.update_many(
        {"company_id": {"$exists": False}},
        {"$set": {"company_id": default["id"]}},
    )
    print(f"Patched {res.modified_count} goals")

    # Custom categories: those with is_default != True and no company_id
    res = db.categories.update_many(
        {"is_default": {"$ne": True}, "company_id": {"$in": [None, ""]}},
        {"$set": {"company_id": default["id"]}},
    )
    print(f"Patched {res.modified_count} custom categories")

    # Also catch any without the field at all
    res = db.categories.update_many(
        {"is_default": {"$ne": True}, "company_id": {"$exists": False}},
        {"$set": {"company_id": default["id"]}},
    )
    print(f"Patched {res.modified_count} more custom categories")

    print("\nMigration complete.")
    print(f"Default company id: {default['id']}")


if __name__ == "__main__":
    main()
