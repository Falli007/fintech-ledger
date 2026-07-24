# Fintech Ledger

A Django-based personal/business finance app: multi-account balance tracking,
an append-only transaction ledger, invoicing, and budgets - built to
demonstrate how a real fintech backend is structured in Django (custom user
model, ORM-level money safety, DRF API, class-based views, admin, tests).

## Screenshots

| Dashboard | Transaction history |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Transaction history](docs/screenshots/transaction_history.png) |

| Invoices | New transaction |
|---|---|
| ![Invoices](docs/screenshots/invoices.png) | ![New transaction](docs/screenshots/new_transaction.png) |

## What it does

- Users hold one or more **accounts** (checking/savings), each with a
  currency and balance.
- Every deposit/withdrawal is an immutable **transaction** row - the account
  balance is never edited directly, it's always derived by replaying
  transactions through `Account.apply_transaction()`, wrapped in a DB
  transaction with row locking to prevent race conditions on concurrent
  writes.
- Users can categorize spending and set monthly **budgets** per category.
- Users can issue **invoices** to clients; marking one paid posts a deposit
  transaction into the issuer's ledger automatically.
- A REST API (Django REST Framework) exposes accounts/transactions/invoices,
  scoped so a user can only ever see their own data.
- A small server-rendered UI (dashboard, transaction history, invoice list)
  covers the same flows with Django forms and class-based views.

## How it was built

1. **Project + apps** - scaffolded with `django-admin startproject
   fintech_ledger`, then two apps: `accounts` (identity) and `ledger`
   (the financial domain). Splitting identity from the money domain keeps
   `AUTH_USER_MODEL` swappable-in-theory and the ledger app testable in
   isolation.
2. **Custom user model** (`accounts.User`) - subclasses `AbstractUser` and
   is wired via `AUTH_USER_MODEL` *before* the first migration, since
   Django doesn't support switching user models after the fact. Adds
   `role` and a `is_verified` (KYC) flag, which real fintech apps need
   almost immediately.
3. **Money-safe models** (`ledger/models.py`) - `Account.balance` is a
   cached total; the only way to change it is
   `Account.apply_transaction()`, which uses `select_for_update()` inside
   `transaction.atomic()` to avoid lost updates under concurrency, and
   raises `ValidationError` on overdraft. `Transaction.save()` refuses to
   run on an already-saved row, enforcing an append-only audit trail at
   the model layer (not just convention).
4. **Admin** - registered with a custom `UserAdmin` subclass for accounts,
   and a `TransactionAdmin` that makes every field read-only and disables
   add/delete, so staff can *observe* the ledger but never mutate history
   by hand.
5. **Business rules as model/serializer methods, not views** - e.g.
   `Invoice.mark_paid()` and `TransactionSerializer.create()` both funnel
   through `apply_transaction()`, so the same invariant (balance always
   matches transaction history) holds whether the write comes from the
   web UI, the API, or the admin.
6. **DRF API** - `OwnedByUserViewSet` is a small base class that filters
   every queryset to `request.user` and stamps the owner on create, so
   every endpoint is private-by-default rather than relying on each view
   to remember an authorization check.
7. **Server-rendered views** - `LoginRequiredMixin` + class-based generic
   views (`ListView`, `CreateView`, `TemplateView`) for the dashboard,
   transaction history/creation, and invoice list/creation. Django's
   built-in `LoginView`/`LogoutView` handle auth.
8. **Tests** (`ledger/tests.py`) - cover the money-safety invariants
   directly (deposit/withdraw math, overdraft rejection, immutability),
   the invoice → ledger side effect, and that the API/views correctly
   deny cross-user access.
9. **UI** - a small hand-rolled design system in `templates/base.html`
   (CSS variables for color/spacing, stat cards, status badges, a fixed
   top nav) shared by every page via `{% block content %}`, rather than
   relying on Django's unstyled default form/table rendering.
10. **Demo data** (`ledger/management/commands/seed_demo.py`) - a Django
    management command that creates one user with three accounts, ~27
    transactions spread across two months and ten categories, five
    invoices covering every status, and three budgets. It's idempotent
    (wipes and recreates the `demo` user each run) so the app always has
    realistic data to look at instead of an empty database.

## Architecture

```mermaid
flowchart TB
    subgraph Client
        Browser[Browser - server-rendered UI]
        APIClient[API client - mobile/JS]
    end

    subgraph Django["Django project: fintech_ledger"]
        URLs[urls.py]
        subgraph AccountsApp["accounts app"]
            User[Custom User model]
            UserAdmin[Admin]
        end
        subgraph LedgerApp["ledger app"]
            Views[Class-based views]
            Forms[Django forms]
            Serializers[DRF serializers]
            APIViews[DRF viewsets]
            Models[Account / Transaction / Invoice / Category / Budget]
            LedgerAdmin[Admin]
        end
        DB[(SQLite / Postgres)]
    end

    Browser -->|HTML forms| URLs
    APIClient -->|JSON over REST| URLs
    URLs --> Views
    URLs --> APIViews
    Views --> Forms
    Forms --> Models
    APIViews --> Serializers
    Serializers --> Models
    Views -.->|LoginRequiredMixin| User
    APIViews -.->|IsAuthenticated + owner filter| User
    Models -->|apply_transaction, atomic + select_for_update| DB
    UserAdmin --> User
    LedgerAdmin --> Models
```

## Data model

```mermaid
erDiagram
    USER ||--o{ ACCOUNT : owns
    USER ||--o{ CATEGORY : defines
    USER ||--o{ BUDGET : sets
    USER ||--o{ INVOICE : issues
    ACCOUNT ||--o{ TRANSACTION : has
    CATEGORY ||--o{ TRANSACTION : tags
    CATEGORY ||--o{ BUDGET : limits

    USER {
        string username
        string role
        bool is_verified
    }
    ACCOUNT {
        string name
        string account_type
        decimal balance
        string currency
    }
    TRANSACTION {
        string kind
        decimal amount
        string description
        datetime created_at
    }
    INVOICE {
        string client_name
        string client_email
        decimal amount
        string status
        date due_date
    }
    BUDGET {
        decimal monthly_limit
    }
```

## Running it locally

```bash
cd fintech_ledger
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt

python manage.py migrate
python manage.py seed_demo      # optional: populate realistic demo data
python manage.py runserver
```

Log in at `http://127.0.0.1:8000/login/` with `demo` / `demopass123` (created
by `seed_demo`) to see the dashboard already populated. Without seeding,
visit `http://127.0.0.1:8000/admin/` (after `createsuperuser`) to create an
`Account` by hand - the UI has no "open account" flow yet, that's the
natural next feature.

The API is browsable at `http://127.0.0.1:8000/api/` (DRF's built-in
browsable API UI).

## Tests

```bash
python manage.py test
```

## Project layout

```
fintech_ledger/
├── accounts/            # custom User model + admin
├── ledger/               # accounts, transactions, invoices, budgets, categories
│   ├── models.py         # money-safety logic lives here
│   ├── forms.py
│   ├── views.py           # server-rendered CBVs
│   ├── serializers.py + api_views.py + api_urls.py   # DRF API
│   ├── admin.py
│   ├── management/commands/seed_demo.py   # realistic demo data
│   └── tests.py
├── templates/             # base.html (design system), registration/login.html
├── docs/screenshots/      # README screenshots
└── fintech_ledger/        # project settings/urls
```

## Notable things intentionally left out

- No real payment rails (Stripe/ACH) - this models the *ledger*, not money
  movement to/from the outside world.
- No Celery/background jobs - invoice overdue-marking, statement emails,
  etc. would be the natural next addition, but they add an infra
  dependency (Redis/broker) this demo intentionally avoids so it stays a
  single `runserver` command.
- No 2FA - noted as a natural extension for the `accounts` app.
