"""Multi-user / workspace auth tests for Kosh."""
import os
import time
import pytest
import requests

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
API = f"{BASE_URL}/api"
ADMIN_EMAIL = "admin@kosh.app"
ADMIN_PASSWORD = "Kosh@Admin2026"


def _login(email, password):
    return requests.post(f"{API}/auth/login", json={"email": email, "password": password})


@pytest.fixture(scope="module")
def admin_token():
    r = _login(ADMIN_EMAIL, ADMIN_PASSWORD)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "access_token" in data and data["user"]["role"] == "admin"
    return data["access_token"]


@pytest.fixture(scope="module")
def admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def default_company(admin_headers):
    r = requests.get(f"{API}/auth/companies", headers=admin_headers)
    assert r.status_code == 200
    companies = r.json()
    d = next((c for c in companies if c["name"] == "Default"), None)
    assert d is not None, f"Default company missing; got {companies}"
    return d


# ---------- AUTH ----------
def test_login_success_structure():
    r = _login(ADMIN_EMAIL, ADMIN_PASSWORD)
    assert r.status_code == 200
    d = r.json()
    assert d["token_type"] == "bearer"
    assert d["user"]["email"] == ADMIN_EMAIL
    assert d["user"]["role"] == "admin"
    assert d["user"]["is_active"] is True


def test_login_wrong_password():
    r = _login(ADMIN_EMAIL, "wrong-pass")
    assert r.status_code == 401


def test_login_unknown_user():
    r = _login("nouser@kosh.app", "whatever")
    assert r.status_code == 401


def test_me_requires_token():
    r = requests.get(f"{API}/auth/me")
    assert r.status_code == 401


def test_me_with_token(admin_headers):
    r = requests.get(f"{API}/auth/me", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["email"] == ADMIN_EMAIL


def test_companies_admin_sees_default(admin_headers, default_company):
    assert default_company["name"] == "Default"


# ---------- LEDGER REQUIRES HEADERS ----------
def test_transactions_requires_bearer():
    r = requests.get(f"{API}/transactions")
    assert r.status_code == 401


def test_transactions_requires_company_header(admin_headers):
    r = requests.get(f"{API}/transactions", headers=admin_headers)
    assert r.status_code == 400


def test_default_company_has_43_plus_txns(admin_headers, default_company):
    h = {**admin_headers, "X-Company-Id": default_company["id"]}
    r = requests.get(f"{API}/transactions", headers=h)
    assert r.status_code == 200
    assert len(r.json()) >= 43, f"Expected >=43 migrated txns, got {len(r.json())}"


def test_insights_summary_and_budget_progress(admin_headers, default_company):
    h = {**admin_headers, "X-Company-Id": default_company["id"]}
    r = requests.get(f"{API}/insights/summary", headers=h)
    assert r.status_code == 200
    assert "total_income" in r.json() and "transaction_count" in r.json()
    r = requests.get(f"{API}/insights/budget-progress", headers=h)
    assert r.status_code == 200
    assert isinstance(r.json(), list)


# ---------- ADMIN GUARD ----------
@pytest.fixture(scope="module")
def member_user(admin_headers):
    ts = int(time.time())
    email = f"test_member_{ts}@kosh.app"
    payload = {"email": email, "password": "Member@123", "name": "TEST Member", "role": "member"}
    r = requests.post(f"{API}/admin/users", headers=admin_headers, json=payload)
    assert r.status_code == 200, r.text
    u = r.json()
    yield {"user": u, "email": email, "password": "Member@123"}
    # cleanup: disable then attempt removal via companies delete won't remove user; leave as is


def test_non_admin_cannot_access_admin_users(member_user):
    r = _login(member_user["email"], member_user["password"])
    assert r.status_code == 200
    tok = r.json()["access_token"]
    r = requests.get(f"{API}/admin/users", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 403


def test_disable_and_reenable_user(admin_headers, member_user):
    uid = member_user["user"]["id"]
    # Disable
    r = requests.put(f"{API}/admin/users/{uid}", headers=admin_headers, json={"is_active": False})
    assert r.status_code == 200 and r.json()["is_active"] is False
    # Login should fail 403
    r2 = _login(member_user["email"], member_user["password"])
    assert r2.status_code == 403
    # Re-enable
    r = requests.put(f"{API}/admin/users/{uid}", headers=admin_headers, json={"is_active": True})
    assert r.status_code == 200 and r.json()["is_active"] is True
    r2 = _login(member_user["email"], member_user["password"])
    assert r2.status_code == 200


def test_reset_password(admin_headers, member_user):
    uid = member_user["user"]["id"]
    new_pw = "NewPass@456"
    r = requests.post(f"{API}/admin/users/{uid}/reset-password",
                      headers=admin_headers, json={"new_password": new_pw})
    assert r.status_code == 200
    # Old password fails
    assert _login(member_user["email"], member_user["password"]).status_code == 401
    # New password works
    assert _login(member_user["email"], new_pw).status_code == 200
    member_user["password"] = new_pw


# ---------- COMPANIES & DATA ISOLATION ----------
@pytest.fixture(scope="module")
def company_a(admin_headers):
    ts = int(time.time())
    r = requests.post(f"{API}/admin/companies", headers=admin_headers,
                      json={"name": f"TEST_CoA_{ts}"})
    assert r.status_code == 200
    c = r.json()
    yield c
    requests.delete(f"{API}/admin/companies/{c['id']}", headers=admin_headers)


@pytest.fixture(scope="module")
def company_b(admin_headers):
    ts = int(time.time())
    r = requests.post(f"{API}/admin/companies", headers=admin_headers,
                      json={"name": f"TEST_CoB_{ts}"})
    assert r.status_code == 200
    c = r.json()
    yield c
    requests.delete(f"{API}/admin/companies/{c['id']}", headers=admin_headers)


def test_data_isolation(admin_headers, company_a, company_b):
    hA = {**admin_headers, "X-Company-Id": company_a["id"]}
    hB = {**admin_headers, "X-Company-Id": company_b["id"]}
    # Create txn in A
    r = requests.post(f"{API}/transactions", headers=hA, json={
        "type": "expense", "amount": 777, "category": "Food & Dining",
        "note": "TEST_isolation_A", "date": "2026-01-10"
    })
    assert r.status_code == 200
    tid_a = r.json()["id"]
    # A sees it
    r = requests.get(f"{API}/transactions", headers=hA)
    assert any(t["id"] == tid_a for t in r.json())
    # B does NOT see it
    r = requests.get(f"{API}/transactions", headers=hB)
    assert all(t["id"] != tid_a for t in r.json())


def test_assign_user_to_company_and_membership(admin_headers, member_user, company_a, company_b):
    uid = member_user["user"]["id"]
    # Assign to A only
    r = requests.post(f"{API}/admin/users/{uid}/companies/{company_a['id']}", headers=admin_headers)
    assert r.status_code == 200
    # Login as member
    tok = _login(member_user["email"], member_user["password"]).json()["access_token"]
    mh = {"Authorization": f"Bearer {tok}"}
    # Member sees company A
    cs = requests.get(f"{API}/auth/companies", headers=mh).json()
    names = [c["id"] for c in cs]
    assert company_a["id"] in names
    assert company_b["id"] not in names, "Member should not see company B"
    # Member cannot access B ledger
    r = requests.get(f"{API}/transactions",
                     headers={**mh, "X-Company-Id": company_b["id"]})
    assert r.status_code == 403
    # Member can access A ledger
    r = requests.get(f"{API}/transactions",
                     headers={**mh, "X-Company-Id": company_a["id"]})
    assert r.status_code == 200
    # Unassign
    r = requests.delete(f"{API}/admin/users/{uid}/companies/{company_a['id']}", headers=admin_headers)
    assert r.status_code == 200
    cs = requests.get(f"{API}/auth/companies", headers=mh).json()
    assert company_a["id"] not in [c["id"] for c in cs]


def test_invalid_company_header_404(admin_headers):
    h = {**admin_headers, "X-Company-Id": "not-a-real-id"}
    r = requests.get(f"{API}/transactions", headers=h)
    assert r.status_code == 404


def test_duplicate_email_rejected(admin_headers, member_user):
    r = requests.post(f"{API}/admin/users", headers=admin_headers, json={
        "email": member_user["email"], "password": "X@1", "name": "dup"
    })
    assert r.status_code == 400
