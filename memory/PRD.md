# Kosh — Personal Finance Manager (PRD)

## Original Problem Statement
"Please create finance mange app for my self where I can easily add ,edit, delete my credit and debit transection and expenses, it should also show me insights in graph"

Subsequent requirement: "make this system so multipule user can access this system and admin should be able to add users in the same, and ledger will be seprate for seprate for each user or may we can create company or project and inside multipule users" → chose **Workspace/Company model** with JWT auth.

## Architecture
- **Backend**: FastAPI + Motor (MongoDB async), UUID ids, all routes under `/api`
- **Auth**: JWT Bearer token (24 h), bcrypt passwords, admin role + member role
- **Ownership**: Company workspaces. `X-Company-Id` header scopes every ledger call.
- **Frontend**: React 19 + React Router v7, Tailwind, Shadcn/UI, Recharts, Sonner

## Collections
- `users`, `companies`, `company_members`, `categories` (default + company-scoped), `transactions`, `budgets`, `goals`

## Implemented (Feb 2026)
### V1 (single-user)
- Transactions CRUD + filters, Categories default+custom, Budgets per category, Savings Goals, Dashboard (area + donut + recent list)
- Bulk import of 43 real transactions (₹15L income / ₹6.9L expense across Jan–Apr 2026)

### V1.1 (multi-user)
- JWT email+password auth; admin auto-seeded from env (idempotent)
- Workspace/Company model — admin creates companies, adds users
- Admin panel: list/create users, disable/enable, reset password, assign users to companies, create/delete companies
- Company switcher in top-right user menu
- `NoWorkspace` empty-state for members without company assignments
- Migration moved existing 43 transactions into a **Default** company under admin

### V1.2 (current)
- Unique company name enforcement (case-insensitive, regex-escaped)
- Date-range picker on Transactions + CSV export respecting all active filters
- Self-service password reset flow:
  - `/forgot-password` page → anti-enumeration response
  - Admin sees pending requests in new "Reset requests" tab with "Copy link" + "Dismiss"
  - `/reset-password/{token}` page → 24h TTL tokens, single-use

## Seeded Admin
- `admin@kosh.app` / `Kosh@Admin2026` (see `/app/memory/test_credentials.md`)

## Tested
- Iteration 1 (single-user): 9/9 backend, UI smoke pass
- Iteration 2 (multi-user): 17/17 backend pytest; frontend pass with high-priority race condition flagged
- Iteration 3 (re-test after fix): 100% frontend — no dev-overlay, no 400 races, NoWorkspace empty-state works

## Backlog
### P1
- Date-range picker on Dashboard
- CSV export, Recurring transactions
- Unique company-name enforcement
- Pydantic validators (amount > 0, ISO date, password min-length)
- `/login` password reset self-service (currently admin-only)

### P2
- Migrate from deprecated `@app.on_event` to FastAPI lifespan
- Rate-limit + brute-force lockout on `/api/auth/login`
- Recharts ResponsiveContainer minHeight (remove initial `width(-1)` warnings)
- Audit tool for legacy Miscellaneous-Expense re-categorisation
