from fastapi import FastAPI, APIRouter, HTTPException
from fastapi.encoders import jsonable_encoder
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Literal
import uuid
from datetime import datetime, timezone
from collections import defaultdict

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI()
api_router = APIRouter(prefix="/api")

# ---------- Default categories ----------
DEFAULT_CATEGORIES = [
    # Expense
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
    # Income
    {"name": "Salary", "type": "income", "icon": "wallet", "color": "#1F4E3D"},
    {"name": "Freelance", "type": "income", "icon": "briefcase", "color": "#5C8065"},
    {"name": "Investments", "type": "income", "icon": "trending-up", "color": "#C5A880"},
    {"name": "Gift", "type": "income", "icon": "gift", "color": "#E8B253"},
    {"name": "Other Income", "type": "income", "icon": "plus-circle", "color": "#829399"},
]

# ---------- Models ----------
class Category(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    type: Literal["income", "expense"]
    icon: str = "circle"
    color: str = "#5C8065"
    is_default: bool = False
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class CategoryCreate(BaseModel):
    name: str
    type: Literal["income", "expense"]
    icon: Optional[str] = "circle"
    color: Optional[str] = "#5C8065"

class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None

class Transaction(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: Literal["income", "expense"]
    amount: float
    category: str
    note: Optional[str] = ""
    date: str  # ISO date string YYYY-MM-DD
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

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
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class BudgetCreate(BaseModel):
    category: str
    amount: float

class BudgetUpdate(BaseModel):
    amount: Optional[float] = None

class SavingsGoal(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    target_amount: float
    saved_amount: float = 0.0
    deadline: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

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

# ---------- Seed defaults ----------
async def seed_defaults():
    count = await db.categories.count_documents({"is_default": True})
    if count == 0:
        docs = []
        for c in DEFAULT_CATEGORIES:
            cat = Category(**c, is_default=True)
            docs.append(cat.model_dump())
        await db.categories.insert_many(docs)

# ---------- Routes ----------
@api_router.get("/")
async def root():
    return {"message": "Finance Manager API"}

# Categories
@api_router.get("/categories", response_model=List[Category])
async def list_categories():
    await seed_defaults()
    items = await db.categories.find({}, {"_id": 0}).sort("name", 1).to_list(1000)
    return items

@api_router.post("/categories", response_model=Category)
async def create_category(payload: CategoryCreate):
    cat = Category(**payload.model_dump(), is_default=False)
    await db.categories.insert_one(cat.model_dump())
    return cat

@api_router.put("/categories/{cat_id}", response_model=Category)
async def update_category(cat_id: str, payload: CategoryUpdate):
    existing = await db.categories.find_one({"id": cat_id}, {"_id": 0})
    if not existing:
        raise HTTPException(404, "Category not found")
    update_data = {k: v for k, v in payload.model_dump().items() if v is not None}
    if update_data:
        await db.categories.update_one({"id": cat_id}, {"$set": update_data})
    updated = await db.categories.find_one({"id": cat_id}, {"_id": 0})
    return updated

@api_router.delete("/categories/{cat_id}")
async def delete_category(cat_id: str):
    existing = await db.categories.find_one({"id": cat_id}, {"_id": 0})
    if not existing:
        raise HTTPException(404, "Category not found")
    if existing.get("is_default"):
        raise HTTPException(400, "Cannot delete default category")
    await db.categories.delete_one({"id": cat_id})
    return {"ok": True}

# Transactions
@api_router.get("/transactions", response_model=List[Transaction])
async def list_transactions(
    type: Optional[str] = None,
    category: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    q = {}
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
    items = await db.transactions.find(q, {"_id": 0}).sort("date", -1).to_list(5000)
    return items

@api_router.post("/transactions", response_model=Transaction)
async def create_transaction(payload: TransactionCreate):
    txn = Transaction(**payload.model_dump())
    await db.transactions.insert_one(txn.model_dump())
    return txn

@api_router.put("/transactions/{txn_id}", response_model=Transaction)
async def update_transaction(txn_id: str, payload: TransactionUpdate):
    existing = await db.transactions.find_one({"id": txn_id}, {"_id": 0})
    if not existing:
        raise HTTPException(404, "Transaction not found")
    update_data = {k: v for k, v in payload.model_dump().items() if v is not None}
    if update_data:
        await db.transactions.update_one({"id": txn_id}, {"$set": update_data})
    updated = await db.transactions.find_one({"id": txn_id}, {"_id": 0})
    return updated

@api_router.delete("/transactions/{txn_id}")
async def delete_transaction(txn_id: str):
    res = await db.transactions.delete_one({"id": txn_id})
    if res.deleted_count == 0:
        raise HTTPException(404, "Transaction not found")
    return {"ok": True}

# Budgets
@api_router.get("/budgets", response_model=List[Budget])
async def list_budgets():
    items = await db.budgets.find({}, {"_id": 0}).to_list(1000)
    return items

@api_router.post("/budgets", response_model=Budget)
async def create_budget(payload: BudgetCreate):
    existing = await db.budgets.find_one({"category": payload.category}, {"_id": 0})
    if existing:
        await db.budgets.update_one({"category": payload.category}, {"$set": {"amount": payload.amount}})
        updated = await db.budgets.find_one({"category": payload.category}, {"_id": 0})
        return updated
    b = Budget(**payload.model_dump())
    await db.budgets.insert_one(b.model_dump())
    return b

@api_router.put("/budgets/{budget_id}", response_model=Budget)
async def update_budget(budget_id: str, payload: BudgetUpdate):
    existing = await db.budgets.find_one({"id": budget_id}, {"_id": 0})
    if not existing:
        raise HTTPException(404, "Budget not found")
    update_data = {k: v for k, v in payload.model_dump().items() if v is not None}
    if update_data:
        await db.budgets.update_one({"id": budget_id}, {"$set": update_data})
    updated = await db.budgets.find_one({"id": budget_id}, {"_id": 0})
    return updated

@api_router.delete("/budgets/{budget_id}")
async def delete_budget(budget_id: str):
    res = await db.budgets.delete_one({"id": budget_id})
    if res.deleted_count == 0:
        raise HTTPException(404, "Budget not found")
    return {"ok": True}

# Savings Goals
@api_router.get("/goals", response_model=List[SavingsGoal])
async def list_goals():
    items = await db.goals.find({}, {"_id": 0}).to_list(1000)
    return items

@api_router.post("/goals", response_model=SavingsGoal)
async def create_goal(payload: SavingsGoalCreate):
    g = SavingsGoal(**payload.model_dump())
    await db.goals.insert_one(g.model_dump())
    return g

@api_router.put("/goals/{goal_id}", response_model=SavingsGoal)
async def update_goal(goal_id: str, payload: SavingsGoalUpdate):
    existing = await db.goals.find_one({"id": goal_id}, {"_id": 0})
    if not existing:
        raise HTTPException(404, "Goal not found")
    update_data = {k: v for k, v in payload.model_dump().items() if v is not None}
    if update_data:
        await db.goals.update_one({"id": goal_id}, {"$set": update_data})
    updated = await db.goals.find_one({"id": goal_id}, {"_id": 0})
    return updated

@api_router.delete("/goals/{goal_id}")
async def delete_goal(goal_id: str):
    res = await db.goals.delete_one({"id": goal_id})
    if res.deleted_count == 0:
        raise HTTPException(404, "Goal not found")
    return {"ok": True}

# Insights
@api_router.get("/insights/summary")
async def insights_summary():
    txns = await db.transactions.find({}, {"_id": 0}).to_list(10000)
    total_income = sum(t["amount"] for t in txns if t["type"] == "income")
    total_expense = sum(t["amount"] for t in txns if t["type"] == "expense")
    balance = total_income - total_expense

    # Monthly trend (last 12 months keyed by YYYY-MM)
    by_month_income = defaultdict(float)
    by_month_expense = defaultdict(float)
    by_category_expense = defaultdict(float)
    by_category_income = defaultdict(float)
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
        {
            "month": m,
            "income": round(by_month_income.get(m, 0), 2),
            "expense": round(by_month_expense.get(m, 0), 2),
        }
        for m in months
    ]

    expense_breakdown = [
        {"category": k, "amount": round(v, 2)}
        for k, v in sorted(by_category_expense.items(), key=lambda x: -x[1])
    ]
    income_breakdown = [
        {"category": k, "amount": round(v, 2)}
        for k, v in sorted(by_category_income.items(), key=lambda x: -x[1])
    ]

    # Current month figures
    current_ym = datetime.now(timezone.utc).strftime("%Y-%m")
    current_month_income = round(by_month_income.get(current_ym, 0), 2)
    current_month_expense = round(by_month_expense.get(current_ym, 0), 2)

    return {
        "total_income": round(total_income, 2),
        "total_expense": round(total_expense, 2),
        "balance": round(balance, 2),
        "current_month_income": current_month_income,
        "current_month_expense": current_month_expense,
        "transaction_count": len(txns),
        "monthly_trend": monthly_trend,
        "expense_breakdown": expense_breakdown,
        "income_breakdown": income_breakdown,
    }

@api_router.get("/insights/budget-progress")
async def budget_progress():
    budgets = await db.budgets.find({}, {"_id": 0}).to_list(1000)
    current_ym = datetime.now(timezone.utc).strftime("%Y-%m")
    txns = await db.transactions.find(
        {"type": "expense", "date": {"$regex": f"^{current_ym}"}}, {"_id": 0}
    ).to_list(5000)
    spent_by_cat = defaultdict(float)
    for t in txns:
        spent_by_cat[t["category"]] += t["amount"]
    result = []
    for b in budgets:
        spent = round(spent_by_cat.get(b["category"], 0), 2)
        result.append({
            "id": b["id"],
            "category": b["category"],
            "amount": b["amount"],
            "spent": spent,
            "remaining": round(b["amount"] - spent, 2),
            "percentage": round((spent / b["amount"]) * 100, 1) if b["amount"] > 0 else 0,
        })
    return result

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
    await seed_defaults()

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
