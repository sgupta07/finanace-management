# Kosh — Personal Finance Manager (PRD)

## Original Problem Statement
"Please create finance mange app for my self where I can easily add ,edit, delete my credit and debit transection and expenses, it should also show me insights in graph"

## User Choices
- **Auth**: None (single-user, personal app)
- **Currency**: INR (₹)
- **Categories**: Default + custom
- **Insights**: All — trend chart, donut, recent activity, budgets, savings goals
- **Design**: Designer's choice → Earthy & Organic light theme (moss green, terracotta, bone white)

## Architecture
- **Backend**: FastAPI + Motor (MongoDB), UUID-based IDs, all routes prefixed `/api`
- **Frontend**: React 19 + React Router, Tailwind, Shadcn/UI, Recharts, Sonner toasts
- **Storage**: MongoDB collections — `categories`, `transactions`, `budgets`, `goals`
- **Fonts**: Cabinet Grotesk (display), Satoshi (body), JetBrains Mono (numbers)

## Implemented (Feb 2026)
- Default categories auto-seeded (10 expense + 5 income)
- Transactions: CRUD + filters (type, category, date range)
- Budgets: monthly cap per category with progress (current month spend tracking)
- Goals: CRUD with target/saved/deadline + progress bar
- Categories: list, add custom, delete custom (defaults protected)
- Dashboard insights: total/balance/income/expense cards, monthly area chart, donut breakdown, recent activity
- Insights endpoints: `/api/insights/summary`, `/api/insights/budget-progress`
- Navigation shell with Kosh branding

## Tested
- 9/9 backend pytest tests passed
- Full UI smoke (nav, txn create/filter, budget create, goals/categories) passed
- 100% success rate per testing_agent_v3 iteration_1

## Backlog (P1)
- Date-range picker on Dashboard
- CSV export of transactions
- Recurring transactions
- Spending alerts / over-budget warnings
- Multi-currency support

## Backlog (P2)
- Lifespan migration (FastAPI startup/shutdown deprecation)
- Input validation: amount > 0, date format
- Mongo uniqueness indexes (category names)
- DialogDescription a11y polish

## Test Credentials
N/A (no auth)
