from fastapi import FastAPI, APIRouter, HTTPException, Request, Depends
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional, Literal
import uuid
from datetime import datetime, timezone, timedelta
from collections import defaultdict
import secrets
import re

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

from auth import (
    hash_password, verify_password, create_access_token,
    get_current_user as _get_current_user, require_admin, get_active_company,
)

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI()
api_router = APIRouter(prefix="/api")

# ---------- Default categories ----------
DEFAULT_CATEGORIES = [
    {"name": "Food & Dining", "type": "expense", "icon": "utensils", "color": "#D26A59"},
    {"name": "Groceries", "type": "expense", "icon": "shopping-basket", "color": "#5C8065"},
    {"name": "Transport", "type": "expense", "icon": "car", "color": "#829399"},
    {"name": "Shopping", "type": "expense", "icon": "shopping-bag", "color": "#C5A880"},
    {"name": "Bills & Utilities", "type": "expense", "icon": "receipt", "color": "#E8B253"},
    {"name": "Entertainment", "type": "expense", "icon": "tv", "color": "#1F4E3D"},
    {"name": "Health", "type": "expense", "icon": "heart-pulse", "color": "#D26A59"},
    {"name": "Travel", "type": "expense", "icon": "plane", "color": "#5C8065"},
    {"name": "Education", "type": "expense", "icon": "book-open", "color": "#829399"},
    {"name": "Other", "type": "expense", "icon": "circle", "color": "#696E69"},
    {"name": "Salary", "type": "income", "icon": "wallet", "color": "#1F4E3D"},
    {"name": "Freelance", "type": "income", "icon": "briefcase", "color": "#5C8065"},
    {"name": "Investments", "type": "income", "icon": "trending-up", "color": "#C5A880"},
    {"name": "Gift", "type": "income", "icon": "gift", "color": "#E8B253"},
    {"name": "Other Income", "type": "income", "icon": "plus-circle", "color": "#829399"},
]


def now_iso():
    return datetime.now(timezone.utc).isoformat()


# ---------- Models ----------
class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    email: str
    name: str
    role: Literal["admin", "member"] = "member"
    is_active: bool = True
    created_at: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class CreateUserRequest(BaseModel):
    email: EmailStr
    password: str
    name: str
    role: Literal["admin", "member"] = "member"
    company_ids: Optional[List[str]] = []

class UpdateUserRequest(BaseModel):
    name: Optional[str] = None
    role: Optional[Literal["admin", "member"]] = None
    is_active: Optional[bool] = None

class ResetPasswordRequest(BaseModel):
    new_password: str

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetWithTokenRequest(BaseModel):
    token: str
    new_password: str

class Company(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    name: str
    created_at: str

class CreateCompanyRequest(BaseModel):
    name: str

class AssignMemberRequest(BaseModel):
    user_id: str

class Category(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    type: Literal["income", "expense"]
    icon: str = "circle"
    color: str = "#5C8065"
    is_default: bool = False
    company_id: Optional[str] = None
    created_at: str = Field(default_factory=now_iso)

class CategoryCreate(BaseModel):
    name: str
    type: Literal["income", "expense"]
    icon: Optional[str] = "circle"
    color: Optional[str] = "#5C8065"

class Transaction(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: Literal["income", "expense"]
    amount: float
    category: str
    note: Optional[str] = ""
    date: str
    company_id: str
    created_by: str
    created_at: str = Field(default_factory=now_iso)

class TransactionCreate(BaseModel):
    type: Literal["income", "expense"]
    amount: float
    category: str
    note: Optional[str] = ""
    date: str

class TransactionUpdate(BaseModel):
    type: Optional[Literal["income", "expense"]] = None
    amount: Optional[float] = None
    category: Optional[str] = None
    note: Optional[str] = None
    date: Optional[str] = None

class Budget(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    category: str
    amount: float
    period: Literal["monthly"] = "monthly"
    company_id: str
    created_at: str = Field(default_factory=now_iso)

class BudgetCreate(BaseModel):
    category: str
    amount: float

class SavingsGoal(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    target_amount: float
    saved_amount: float = 0.0
    deadline: Optional[str] = None
    company_id: str
    created_at: str = Field(default_factory=now_iso)

class SavingsGoalCreate(BaseModel):
    name: str
    target_amount: float
    saved_amount: Optional[float] = 0.0
    deadline: Optional[str] = None

class SavingsGoalUpdate(BaseModel):
    name: Optional[str] = None
    target_amount: Optional[float] = None
    saved_amount: Optional[float] = None
    deadline: Optional[str] = None


# ---------- Dependencies ----------
async def current_user(request: Request) -> dict:
    return await _get_current_user(request, db)

async def admin_user(request: Request) -> dict:
    user = await current_user(request)
    return await require_admin(user)

async def active_company(request: Request, user: dict = Depends(current_user)) -> dict:
    return await get_active_company(request, db, user)


# ---------- Seeding ----------
async def seed_defaults_global():
    count = await db.categories.count_documents({"is_default": True})
    if count == 0:
        for c in DEFAULT_CATEGORIES:
            doc = Category(**c, is_default=True, company_id=None).model_dump()
            await db.categories.insert_one(doc)


async def seed_admin():
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@kosh.app").lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "Kosh@Admin2026")
    existing = await db.users.find_one({"email": admin_email})
    if not existing:
        u = {
            "id": str(uuid.uuid4()),
            "email": admin_email,
            "name": "Admin",
            "password_hash": hash_password(admin_password),
            "role": "admin",
            "is_active": True,
            "created_at": now_iso(),
        }
        await db.users.insert_one(u)
    else:
        # Re-sync hash if env password changed
        if not verify_password(admin_password, existing["password_hash"]):
            await db.users.update_one(
                {"email": admin_email},
                {"$set": {"password_hash": hash_password(admin_password), "role": "admin", "is_active": True}},
            )


async def ensure_indexes():
    await db.users.create_index("email", unique=True)
    await db.companies.create_index("name")
    await db.company_members.create_index([("company_id", 1), ("user_id", 1)], unique=True)


def public_user(u: dict) -> dict:
    return {
        "id": u["id"],
        "email": u["email"],
        "name": u["name"],
        "role": u.get("role", "member"),
        "is_active": u.get("is_active", True),
        "created_at": u.get("created_at"),
    }


# ---------- Auth routes ----------
@api_router.post("/auth/login")
async def login(payload: LoginRequest):
    email = payload.email.lower()
    user = await db.users.find_one({"email": email})
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(401, "Invalid email or password")
    if not user.get("is_active", True):
        raise HTTPException(403, "Account disabled")
    token = create_access_token(user["id"], user["email"], user.get("role", "member"))
    return {"access_token": token, "token_type": "bearer", "user": public_user(user)}


@api_router.get("/auth/me")
async def me(user: dict = Depends(current_user)):
    return public_user(user)


@api_router.get("/auth/companies")
async def my_companies(user: dict = Depends(current_user)):
    """List companies the current user can access."""
    if user.get("role") == "admin":
        companies = await db.companies.find({}, {"_id": 0}).sort("created_at", 1).to_list(1000)
    else:
        memberships = await db.company_members.find({"user_id": user["id"]}, {"_id": 0}).to_list(1000)
        ids = [m["company_id"] for m in memberships]
        companies = await db.companies.find({"id": {"$in": ids}}, {"_id": 0}).to_list(1000)
    return companies


# ---------- Password reset (user-initiated, admin-mediated) ----------
RESET_TOKEN_TTL_HOURS = 24


@api_router.post("/auth/forgot-password")
async def forgot_password(payload: ForgotPasswordRequest):
    """Create a reset request. Always returns 200 (no email-enumeration)."""
    email = payload.email.lower().strip()
    user = await db.users.find_one({"email": email}, {"_id": 0})
    if user and user.get("is_active", True):
        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        await db.password_reset_tokens.insert_one({
            "id": str(uuid.uuid4()),
            "token": token,
            "user_id": user["id"],
            "email": user["email"],
            "created_at": now.isoformat(),
            "expires_at": (now + timedelta(hours=RESET_TOKEN_TTL_HOURS)).isoformat(),
            "used": False,
        })
    return {"ok": True, "message": "If that email exists, your admin has been notified."}


@api_router.get("/auth/reset-password/{token}")
async def reset_token_info(token: str):
    """Validate token for UI display. Returns email if valid."""
    rec = await db.password_reset_tokens.find_one({"token": token}, {"_id": 0})
    if not rec or rec.get("used"):
        raise HTTPException(404, "Reset link is invalid or already used")
    expires = datetime.fromisoformat(rec["expires_at"])
    if datetime.now(timezone.utc) > expires:
        raise HTTPException(410, "Reset link has expired")
    return {"email": rec["email"]}


@api_router.post("/auth/reset-password")
async def reset_password_with_token(payload: ResetWithTokenRequest):
    if len(payload.new_password) < 6:
        raise HTTPException(400, "Password must be at least 6 characters")
    rec = await db.password_reset_tokens.find_one({"token": payload.token}, {"_id": 0})
    if not rec or rec.get("used"):
        raise HTTPException(404, "Reset link is invalid or already used")
    expires = datetime.fromisoformat(rec["expires_at"])
    if datetime.now(timezone.utc) > expires:
        raise HTTPException(410, "Reset link has expired")
    await db.users.update_one(
        {"id": rec["user_id"]},
        {"$set": {"password_hash": hash_password(payload.new_password)}},
    )
    await db.password_reset_tokens.update_one(
        {"token": payload.token},
        {"$set": {"used": True, "consumed_at": now_iso()}},
    )
    return {"ok": True}


@api_router.get("/admin/password-reset-requests")
async def admin_list_reset_requests(_: dict = Depends(admin_user)):
    now = datetime.now(timezone.utc).isoformat()
    items = await db.password_reset_tokens.find(
        {"used": False, "expires_at": {"$gt": now}}, {"_id": 0}
    ).sort("created_at", -1).to_list(500)
    return items


@api_router.delete("/admin/password-reset-requests/{token}")
async def admin_dismiss_reset_request(token: str, _: dict = Depends(admin_user)):
    res = await db.password_reset_tokens.update_one(
        {"token": token}, {"$set": {"used": True, "consumed_at": now_iso(), "dismissed": True}}
    )
    if res.matched_count == 0:
        raise HTTPException(404, "Request not found")
    return {"ok": True}




# ---------- Admin: Users ----------
@api_router.get("/admin/users")
async def list_users(_: dict = Depends(admin_user)):
    users = await db.users.find({}, {"_id": 0, "password_hash": 0}).sort("created_at", 1).to_list(1000)
    # Batch-fetch all memberships once (avoids N+1)
    all_memberships = await db.company_members.find({}, {"_id": 0, "user_id": 1, "company_id": 1}).to_list(10000)
    membership_map = defaultdict(list)
    for m in all_memberships:
        membership_map[m["user_id"]].append(m["company_id"])
    for u in users:
        u["company_ids"] = membership_map.get(u["id"], [])
    return users


@api_router.post("/admin/users")
async def create_user(payload: CreateUserRequest, _: dict = Depends(admin_user)):
    email = payload.email.lower()
    if await db.users.find_one({"email": email}):
        raise HTTPException(400, "Email already exists")
    user_id = str(uuid.uuid4())
    doc = {
        "id": user_id,
        "email": email,
        "name": payload.name,
        "password_hash": hash_password(payload.password),
        "role": payload.role,
        "is_active": True,
        "created_at": now_iso(),
    }
    await db.users.insert_one(doc)
    # Assign to companies
    for cid in payload.company_ids or []:
        await db.company_members.update_one(
            {"company_id": cid, "user_id": user_id},
            {"$setOnInsert": {"id": str(uuid.uuid4()), "company_id": cid, "user_id": user_id, "joined_at": now_iso()}},
            upsert=True,
        )
    return public_user(doc)


@api_router.put("/admin/users/{user_id}")
async def update_user(user_id: str, payload: UpdateUserRequest, _: dict = Depends(admin_user)):
    existing = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not existing:
        raise HTTPException(404, "User not found")
    update = {k: v for k, v in payload.model_dump().items() if v is not None}
    if update:
        await db.users.update_one({"id": user_id}, {"$set": update})
    updated = await db.users.find_one({"id": user_id}, {"_id": 0})
    return public_user(updated)


@api_router.post("/admin/users/{user_id}/reset-password")
async def admin_reset_password(user_id: str, payload: ResetPasswordRequest, _: dict = Depends(admin_user)):
    existing = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not existing:
        raise HTTPException(404, "User not found")
    await db.users.update_one({"id": user_id}, {"$set": {"password_hash": hash_password(payload.new_password)}})
    return {"ok": True}


@api_router.post("/admin/users/{user_id}/companies/{company_id}")
async def assign_user(user_id: str, company_id: str, _: dict = Depends(admin_user)):
    if not await db.users.find_one({"id": user_id}):
        raise HTTPException(404, "User not found")
    if not await db.companies.find_one({"id": company_id}):
        raise HTTPException(404, "Company not found")
    await db.company_members.update_one(
        {"company_id": company_id, "user_id": user_id},
        {"$setOnInsert": {"id": str(uuid.uuid4()), "company_id": company_id, "user_id": user_id, "joined_at": now_iso()}},
        upsert=True,
    )
    return {"ok": True}


@api_router.delete("/admin/users/{user_id}/companies/{company_id}")
async def unassign_user(user_id: str, company_id: str, _: dict = Depends(admin_user)):
    await db.company_members.delete_one({"company_id": company_id, "user_id": user_id})
    return {"ok": True}


# ---------- Admin: Companies ----------
@api_router.get("/admin/companies")
async def admin_list_companies(_: dict = Depends(admin_user)):
    cs = await db.companies.find({}, {"_id": 0}).sort("created_at", 1).to_list(1000)
    for c in cs:
        c["member_count"] = await db.company_members.count_documents({"company_id": c["id"]})
    return cs


@api_router.post("/admin/companies")
async def create_company(payload: CreateCompanyRequest, _: dict = Depends(admin_user)):
    name = payload.name.strip()
    if not name:
        raise HTTPException(400, "Company name required")
    existing = await db.companies.find_one({"name": {"$regex": f"^{re.escape(name)}$", "$options": "i"}})
    if existing:
        raise HTTPException(400, "A company with this name already exists")
    c = {"id": str(uuid.uuid4()), "name": name, "created_at": now_iso()}
    await db.companies.insert_one(c)
    c.pop("_id", None)
    return c


@api_router.delete("/admin/companies/{company_id}")
async def delete_company(company_id: str, _: dict = Depends(admin_user)):
    if not await db.companies.find_one({"id": company_id}):
        raise HTTPException(404, "Company not found")
    await db.companies.delete_one({"id": company_id})
    await db.company_members.delete_many({"company_id": company_id})
    await db.transactions.delete_many({"company_id": company_id})
    await db.budgets.delete_many({"company_id": company_id})
    await db.goals.delete_many({"company_id": company_id})
    await db.categories.delete_many({"company_id": company_id, "is_default": False})
    return {"ok": True}


# ---------- Categories (scoped) ----------
@api_router.get("/categories")
async def list_categories(company: dict = Depends(active_company)):
    items = await db.categories.find(
        {"$or": [{"is_default": True}, {"company_id": company["id"]}]},
        {"_id": 0},
    ).sort("name", 1).to_list(1000)
    return items


@api_router.post("/categories")
async def create_category(payload: CategoryCreate, company: dict = Depends(active_company)):
    cat = Category(**payload.model_dump(), is_default=False, company_id=company["id"])
    await db.categories.insert_one(cat.model_dump())
    return cat.model_dump()


@api_router.delete("/categories/{cat_id}")
async def delete_category(cat_id: str, company: dict = Depends(active_company)):
    existing = await db.categories.find_one({"id": cat_id}, {"_id": 0})
    if not existing:
        raise HTTPException(404, "Category not found")
    if existing.get("is_default"):
        raise HTTPException(400, "Cannot delete default category")
    if existing.get("company_id") != company["id"]:
        raise HTTPException(403, "Not your category")
    await db.categories.delete_one({"id": cat_id})
    return {"ok": True}


# ---------- Transactions ----------
@api_router.get("/transactions")
async def list_transactions(
    type: Optional[str] = None,
    category: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 1000,
    skip: int = 0,
    company: dict = Depends(active_company),
):
    q = {"company_id": company["id"]}
    if type:
        q["type"] = type
    if category:
        q["category"] = category
    if start_date or end_date:
        q["date"] = {}
        if start_date:
            q["date"]["$gte"] = start_date
        if end_date:
            q["date"]["$lte"] = end_date
    safe_limit = max(1, min(limit, 5000))
    safe_skip = max(0, skip)
    items = (
        await db.transactions.find(q, {"_id": 0})
        .sort("date", -1)
        .skip(safe_skip)
        .limit(safe_limit)
        .to_list(safe_limit)
    )
    return items


@api_router.post("/transactions")
async def create_transaction(
    payload: TransactionCreate,
    user: dict = Depends(current_user),
    company: dict = Depends(active_company),
):
    txn = Transaction(**payload.model_dump(), company_id=company["id"], created_by=user["id"])
    await db.transactions.insert_one(txn.model_dump())
    return txn.model_dump()


@api_router.put("/transactions/{txn_id}")
async def update_transaction(txn_id: str, payload: TransactionUpdate, company: dict = Depends(active_company)):
    existing = await db.transactions.find_one({"id": txn_id, "company_id": company["id"]}, {"_id": 0})
    if not existing:
        raise HTTPException(404, "Transaction not found")
    update = {k: v for k, v in payload.model_dump().items() if v is not None}
    if update:
        await db.transactions.update_one({"id": txn_id}, {"$set": update})
    return await db.transactions.find_one({"id": txn_id}, {"_id": 0})


@api_router.delete("/transactions/{txn_id}")
async def delete_transaction(txn_id: str, company: dict = Depends(active_company)):
    res = await db.transactions.delete_one({"id": txn_id, "company_id": company["id"]})
    if res.deleted_count == 0:
        raise HTTPException(404, "Transaction not found")
    return {"ok": True}


# ---------- Budgets ----------
@api_router.get("/budgets")
async def list_budgets(company: dict = Depends(active_company)):
    return await db.budgets.find({"company_id": company["id"]}, {"_id": 0}).to_list(1000)


@api_router.post("/budgets")
async def create_budget(payload: BudgetCreate, company: dict = Depends(active_company)):
    existing = await db.budgets.find_one({"category": payload.category, "company_id": company["id"]}, {"_id": 0})
    if existing:
        await db.budgets.update_one(
            {"id": existing["id"]}, {"$set": {"amount": payload.amount}}
        )
        return await db.budgets.find_one({"id": existing["id"]}, {"_id": 0})
    b = Budget(**payload.model_dump(), company_id=company["id"])
    await db.budgets.insert_one(b.model_dump())
    return b.model_dump()


@api_router.delete("/budgets/{budget_id}")
async def delete_budget(budget_id: str, company: dict = Depends(active_company)):
    res = await db.budgets.delete_one({"id": budget_id, "company_id": company["id"]})
    if res.deleted_count == 0:
        raise HTTPException(404, "Budget not found")
    return {"ok": True}


# ---------- Goals ----------
@api_router.get("/goals")
async def list_goals(company: dict = Depends(active_company)):
    return await db.goals.find({"company_id": company["id"]}, {"_id": 0}).to_list(1000)


@api_router.post("/goals")
async def create_goal(payload: SavingsGoalCreate, company: dict = Depends(active_company)):
    g = SavingsGoal(**payload.model_dump(), company_id=company["id"])
    await db.goals.insert_one(g.model_dump())
    return g.model_dump()


@api_router.put("/goals/{goal_id}")
async def update_goal(goal_id: str, payload: SavingsGoalUpdate, company: dict = Depends(active_company)):
    existing = await db.goals.find_one({"id": goal_id, "company_id": company["id"]}, {"_id": 0})
    if not existing:
        raise HTTPException(404, "Goal not found")
    update = {k: v for k, v in payload.model_dump().items() if v is not None}
    if update:
        await db.goals.update_one({"id": goal_id}, {"$set": update})
    return await db.goals.find_one({"id": goal_id}, {"_id": 0})


@api_router.delete("/goals/{goal_id}")
async def delete_goal(goal_id: str, company: dict = Depends(active_company)):
    res = await db.goals.delete_one({"id": goal_id, "company_id": company["id"]})
    if res.deleted_count == 0:
        raise HTTPException(404, "Goal not found")
    return {"ok": True}


# ---------- Insights (scoped) ----------
@api_router.get("/insights/summary")
async def insights_summary(company: dict = Depends(active_company)):
    txns = await db.transactions.find(
        {"company_id": company["id"]},
        {"_id": 0, "type": 1, "amount": 1, "category": 1, "date": 1},
    ).to_list(20000)
    total_income = sum(t["amount"] for t in txns if t["type"] == "income")
    total_expense = sum(t["amount"] for t in txns if t["type"] == "expense")
    by_month_income, by_month_expense = defaultdict(float), defaultdict(float)
    by_category_expense, by_category_income = defaultdict(float), defaultdict(float)
    for t in txns:
        ym = (t.get("date") or "")[:7]
        if t["type"] == "income":
            by_month_income[ym] += t["amount"]
            by_category_income[t["category"]] += t["amount"]
        else:
            by_month_expense[ym] += t["amount"]
            by_category_expense[t["category"]] += t["amount"]
    months = sorted(set(list(by_month_income.keys()) + list(by_month_expense.keys())))
    monthly_trend = [
        {"month": m, "income": round(by_month_income.get(m, 0), 2), "expense": round(by_month_expense.get(m, 0), 2)}
        for m in months
    ]
    expense_breakdown = [{"category": k, "amount": round(v, 2)} for k, v in sorted(by_category_expense.items(), key=lambda x: -x[1])]
    income_breakdown = [{"category": k, "amount": round(v, 2)} for k, v in sorted(by_category_income.items(), key=lambda x: -x[1])]
    current_ym = datetime.now(timezone.utc).strftime("%Y-%m")
    return {
        "total_income": round(total_income, 2),
        "total_expense": round(total_expense, 2),
        "balance": round(total_income - total_expense, 2),
        "current_month_income": round(by_month_income.get(current_ym, 0), 2),
        "current_month_expense": round(by_month_expense.get(current_ym, 0), 2),
        "transaction_count": len(txns),
        "monthly_trend": monthly_trend,
        "expense_breakdown": expense_breakdown,
        "income_breakdown": income_breakdown,
    }


@api_router.get("/insights/budget-progress")
async def budget_progress(company: dict = Depends(active_company)):
    budgets = await db.budgets.find({"company_id": company["id"]}, {"_id": 0}).to_list(1000)
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1).strftime("%Y-%m-%d")
    # First day of next month (string compare-safe since YYYY-MM-DD)
    if now.month == 12:
        next_month = now.replace(year=now.year + 1, month=1, day=1)
    else:
        next_month = now.replace(month=now.month + 1, day=1)
    month_end = next_month.strftime("%Y-%m-%d")
    txns = await db.transactions.find(
        {
            "company_id": company["id"],
            "type": "expense",
            "date": {"$gte": month_start, "$lt": month_end},
        },
        {"_id": 0, "category": 1, "amount": 1},
    ).to_list(10000)
    spent = defaultdict(float)
    for t in txns:
        spent[t["category"]] += t["amount"]
    out = []
    for b in budgets:
        s = round(spent.get(b["category"], 0), 2)
        out.append({
            "id": b["id"], "category": b["category"], "amount": b["amount"], "spent": s,
            "remaining": round(b["amount"] - s, 2),
            "percentage": round((s / b["amount"]) * 100, 1) if b["amount"] > 0 else 0,
        })
    return out


# ---------- Health ----------
@api_router.get("/")
async def root():
    return {"message": "Kosh API"}


app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@app.on_event("startup")
async def on_startup():
    await ensure_indexes()
    await seed_defaults_global()
    await seed_admin()


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
