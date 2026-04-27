import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://expense-manager-901.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"


@pytest.fixture(scope="module")
def s():
    sess = requests.Session()
    sess.headers.update({"Content-Type": "application/json"})
    return sess


# ---- Categories ----
def test_categories_seeded(s):
    r = s.get(f"{API}/categories")
    assert r.status_code == 200
    data = r.json()
    defaults = [c for c in data if c.get("is_default")]
    assert len(defaults) >= 15
    names = {c["name"] for c in defaults}
    assert "Food & Dining" in names and "Salary" in names


def test_create_and_delete_custom_category(s):
    r = s.post(f"{API}/categories", json={"name": "TEST_Coffee", "type": "expense", "color": "#5C8065"})
    assert r.status_code == 200
    cat = r.json()
    assert cat["name"] == "TEST_Coffee" and cat["is_default"] is False
    cid = cat["id"]
    # Verify listed
    listed = s.get(f"{API}/categories").json()
    assert any(c["id"] == cid for c in listed)
    # Delete
    r = s.delete(f"{API}/categories/{cid}")
    assert r.status_code == 200


def test_cannot_delete_default_category(s):
    cats = s.get(f"{API}/categories").json()
    default = next(c for c in cats if c.get("is_default"))
    r = s.delete(f"{API}/categories/{default['id']}")
    assert r.status_code == 400


# ---- Transactions ----
@pytest.fixture(scope="module")
def txn_ids(s):
    ids = []
    yield ids
    for tid in ids:
        s.delete(f"{API}/transactions/{tid}")


def test_create_income_and_expense(s, txn_ids):
    r1 = s.post(f"{API}/transactions", json={
        "type": "income", "amount": 50000, "category": "Salary",
        "note": "TEST_salary", "date": "2026-01-05"
    })
    assert r1.status_code == 200
    t1 = r1.json(); assert t1["amount"] == 50000
    txn_ids.append(t1["id"])

    r2 = s.post(f"{API}/transactions", json={
        "type": "expense", "amount": 1200, "category": "Food & Dining",
        "note": "TEST_dinner", "date": "2026-01-06"
    })
    assert r2.status_code == 200
    txn_ids.append(r2.json()["id"])

    # Persistence check via GET
    lst = s.get(f"{API}/transactions").json()
    assert any(x["id"] == t1["id"] for x in lst)


def test_filter_transactions(s):
    r = s.get(f"{API}/transactions", params={"type": "expense"})
    assert r.status_code == 200
    assert all(t["type"] == "expense" for t in r.json())

    r = s.get(f"{API}/transactions", params={"category": "Salary"})
    assert all(t["category"] == "Salary" for t in r.json())

    r = s.get(f"{API}/transactions", params={"start_date": "2026-01-01", "end_date": "2026-01-31"})
    assert all("2026-01-01" <= t["date"] <= "2026-01-31" for t in r.json())


def test_update_and_delete_transaction(s):
    r = s.post(f"{API}/transactions", json={
        "type": "expense", "amount": 100, "category": "Transport",
        "note": "TEST_bus", "date": "2026-01-07"
    })
    tid = r.json()["id"]
    r2 = s.put(f"{API}/transactions/{tid}", json={"amount": 250, "note": "TEST_cab"})
    assert r2.status_code == 200
    assert r2.json()["amount"] == 250 and r2.json()["note"] == "TEST_cab"
    # verify persistence
    got = s.get(f"{API}/transactions").json()
    assert any(x["id"] == tid and x["amount"] == 250 for x in got)
    # delete
    assert s.delete(f"{API}/transactions/{tid}").status_code == 200
    got = s.get(f"{API}/transactions").json()
    assert not any(x["id"] == tid for x in got)


# ---- Budgets ----
def test_budget_upsert_and_progress_and_delete(s):
    r = s.post(f"{API}/budgets", json={"category": "Food & Dining", "amount": 5000})
    assert r.status_code == 200
    bid = r.json()["id"]
    # upsert: same category again updates amount
    r2 = s.post(f"{API}/budgets", json={"category": "Food & Dining", "amount": 8000})
    assert r2.status_code == 200 and r2.json()["amount"] == 8000

    prog = s.get(f"{API}/insights/budget-progress")
    assert prog.status_code == 200
    arr = prog.json()
    item = next((x for x in arr if x["category"] == "Food & Dining"), None)
    assert item is not None
    for k in ("spent", "remaining", "percentage", "amount"):
        assert k in item

    assert s.delete(f"{API}/budgets/{bid}").status_code == 200


# ---- Goals ----
def test_goals_crud(s):
    r = s.post(f"{API}/goals", json={"name": "TEST_Emergency", "target_amount": 100000, "saved_amount": 20000})
    assert r.status_code == 200
    gid = r.json()["id"]

    lst = s.get(f"{API}/goals").json()
    assert any(g["id"] == gid for g in lst)

    r2 = s.put(f"{API}/goals/{gid}", json={"saved_amount": 30000})
    assert r2.status_code == 200 and r2.json()["saved_amount"] == 30000

    assert s.delete(f"{API}/goals/{gid}").status_code == 200


# ---- Insights Summary ----
def test_insights_summary_structure(s):
    r = s.get(f"{API}/insights/summary")
    assert r.status_code == 200
    d = r.json()
    for k in ("total_income", "total_expense", "balance", "monthly_trend", "expense_breakdown"):
        assert k in d
    # monthly_trend sorted ascending by YYYY-MM
    months = [m["month"] for m in d["monthly_trend"]]
    assert months == sorted(months)
    # expense_breakdown sorted desc
    amts = [e["amount"] for e in d["expense_breakdown"]]
    assert amts == sorted(amts, reverse=True)
