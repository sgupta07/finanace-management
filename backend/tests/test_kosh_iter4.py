"""Iteration 4: unique company name, forgot/reset password flow."""
import os
import time
import pytest
import requests

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
API = f"{BASE_URL}/api"
ADMIN_EMAIL = "admin@kosh.app"
ADMIN_PASSWORD = "Kosh@Admin2026"


@pytest.fixture(scope="module")
def admin_headers():
    r = requests.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}", "Content-Type": "application/json"}


# ---------- Unique company name ----------
def test_create_company_duplicate_default_rejected(admin_headers):
    r = requests.post(f"{API}/admin/companies", headers=admin_headers, json={"name": "Default"})
    assert r.status_code == 400


def test_create_company_case_insensitive_uppercase(admin_headers):
    r = requests.post(f"{API}/admin/companies", headers=admin_headers, json={"name": "DEFAULT"})
    assert r.status_code == 400


def test_create_company_case_insensitive_lowercase(admin_headers):
    r = requests.post(f"{API}/admin/companies", headers=admin_headers, json={"name": "default"})
    assert r.status_code == 400


def test_create_company_unique_succeeds(admin_headers):
    name = f"TEST_Iter4_{int(time.time())}"
    r = requests.post(f"{API}/admin/companies", headers=admin_headers, json={"name": name})
    assert r.status_code == 200
    cid = r.json()["id"]
    # cleanup
    requests.delete(f"{API}/admin/companies/{cid}", headers=admin_headers)


# ---------- Forgot/Reset password ----------
@pytest.fixture(scope="module")
def member_user(admin_headers):
    """Create a fresh member to run reset flow against (NEVER use admin to avoid lockout)."""
    ts = int(time.time())
    email = f"test_reset_{ts}@kosh.app"
    pw = "InitPass@123"
    r = requests.post(f"{API}/admin/users", headers=admin_headers, json={
        "email": email, "password": pw, "name": "TEST Reset", "role": "member"
    })
    assert r.status_code == 200, r.text
    return {"id": r.json()["id"], "email": email, "password": pw}


def test_forgot_password_known_email_creates_token(admin_headers, member_user):
    r = requests.post(f"{API}/auth/forgot-password", json={"email": member_user["email"]})
    assert r.status_code == 200
    assert r.json().get("ok") is True
    # admin can list
    lst = requests.get(f"{API}/admin/password-reset-requests", headers=admin_headers)
    assert lst.status_code == 200
    assert any(x["email"] == member_user["email"] for x in lst.json())


def test_forgot_password_unknown_email_returns_200_no_enum(admin_headers):
    before = requests.get(f"{API}/admin/password-reset-requests", headers=admin_headers).json()
    r = requests.post(f"{API}/auth/forgot-password", json={"email": "ghost_unknown@example.com"})
    assert r.status_code == 200
    after = requests.get(f"{API}/admin/password-reset-requests", headers=admin_headers).json()
    # No new token created for non-existent user
    assert len(after) == len(before)


def test_admin_list_reset_requests_requires_admin(member_user):
    tok = requests.post(f"{API}/auth/login", json={"email": member_user["email"], "password": member_user["password"]}).json()["access_token"]
    r = requests.get(f"{API}/admin/password-reset-requests", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 403


def test_reset_token_get_invalid_returns_404():
    r = requests.get(f"{API}/auth/reset-password/not-a-real-token")
    assert r.status_code == 404


def test_reset_password_full_flow(admin_headers, member_user):
    # 1. Request reset
    requests.post(f"{API}/auth/forgot-password", json={"email": member_user["email"]})
    # 2. Admin lists & finds token
    lst = requests.get(f"{API}/admin/password-reset-requests", headers=admin_headers).json()
    rec = next(x for x in lst if x["email"] == member_user["email"])
    token = rec["token"]
    # 3. GET token info returns email
    r = requests.get(f"{API}/auth/reset-password/{token}")
    assert r.status_code == 200
    assert r.json()["email"] == member_user["email"]
    # 4. Reset with short pw → 400
    r = requests.post(f"{API}/auth/reset-password", json={"token": token, "new_password": "abc"})
    assert r.status_code == 400
    # 5. Reset with valid pw → 200
    new_pw = "BrandNew@456"
    r = requests.post(f"{API}/auth/reset-password", json={"token": token, "new_password": new_pw})
    assert r.status_code == 200
    # 6. Old password fails
    assert requests.post(f"{API}/auth/login", json={"email": member_user["email"], "password": member_user["password"]}).status_code == 401
    # 7. New password works
    assert requests.post(f"{API}/auth/login", json={"email": member_user["email"], "password": new_pw}).status_code == 200
    # 8. Token cannot be reused
    r = requests.post(f"{API}/auth/reset-password", json={"token": token, "new_password": "Another@789"})
    assert r.status_code == 404
    # 9. GET token info on used token → 404
    r = requests.get(f"{API}/auth/reset-password/{token}")
    assert r.status_code == 404


def test_admin_dismiss_reset_request(admin_headers, member_user):
    # Create a fresh token
    requests.post(f"{API}/auth/forgot-password", json={"email": member_user["email"]})
    lst = requests.get(f"{API}/admin/password-reset-requests", headers=admin_headers).json()
    rec = next(x for x in lst if x["email"] == member_user["email"])
    token = rec["token"]
    # Dismiss
    r = requests.delete(f"{API}/admin/password-reset-requests/{token}", headers=admin_headers)
    assert r.status_code == 200
    # No longer listed
    after = requests.get(f"{API}/admin/password-reset-requests", headers=admin_headers).json()
    assert all(x["token"] != token for x in after)
    # Dismiss unknown token → 404
    r = requests.delete(f"{API}/admin/password-reset-requests/nope", headers=admin_headers)
    assert r.status_code == 404


# ---------- Regression: admin login still works ----------
def test_admin_login_still_works():
    r = requests.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200
