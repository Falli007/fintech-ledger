import random
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from ledger.models import Account, Budget, Category, Invoice, Transaction


class Command(BaseCommand):
    """Populates the database with a realistic demo user, multiple
    accounts, a spread of categorized transactions over the last two
    months, several invoices in different states, and budgets -- so the
    UI has enough data to actually look like a product instead of an
    empty scaffold. Safe to re-run: it wipes and recreates the 'demo'
    user's data each time."""

    help = "Seed the database with a rich fintech demo dataset."

    def handle(self, *args, **options):
        User.objects.filter(username="demo").delete()
        user = User.objects.create_superuser(
            username="demo",
            password="demopass123",
            email="demo@vantageledger.example",
            first_name="Jordan",
            last_name="Avery",
            is_verified=True,
        )

        categories = {
            name: Category.objects.create(owner=user, name=name)
            for name in [
                "Salary",
                "Freelance Income",
                "Rent",
                "Groceries",
                "Utilities",
                "Dining Out",
                "Transport",
                "Entertainment",
                "Software & Subscriptions",
                "Transfer",
            ]
        }

        checking = Account.objects.create(
            owner=user, name="Everyday Checking", account_type=Account.AccountType.CHECKING
        )
        savings = Account.objects.create(
            owner=user, name="High-Yield Savings", account_type=Account.AccountType.SAVINGS
        )
        business = Account.objects.create(
            owner=user, name="Business Ops", account_type=Account.AccountType.CHECKING
        )

        now = timezone.now()

        # (days_ago, account, kind, amount, category, description)
        activity = [
            (58, checking, "DEPOSIT", "4200.00", "Salary", "Payroll - Northwind Inc"),
            (56, checking, "WITHDRAWAL", "1450.00", "Rent", "Monthly rent"),
            (55, checking, "WITHDRAWAL", "62.40", "Groceries", "Whole Foods"),
            (52, checking, "WITHDRAWAL", "145.00", "Utilities", "Electric & gas"),
            (50, checking, "WITHDRAWAL", "38.90", "Dining Out", "Ramen Bar"),
            (47, checking, "WITHDRAWAL", "54.00", "Transport", "Metro pass"),
            (45, savings, "DEPOSIT", "600.00", "Transfer", "Monthly savings transfer"),
            (44, checking, "WITHDRAWAL", "600.00", "Transfer", "To High-Yield Savings"),
            (41, checking, "WITHDRAWAL", "15.99", "Software & Subscriptions", "Cloud storage"),
            (39, checking, "WITHDRAWAL", "72.10", "Groceries", "Trader Joe's"),
            (36, checking, "WITHDRAWAL", "120.00", "Entertainment", "Concert tickets"),
            (33, business, "DEPOSIT", "3200.00", "Freelance Income", "Invoice payment - Acme Co"),
            (30, checking, "WITHDRAWAL", "44.25", "Dining Out", "Thai Orchid"),
            (28, checking, "DEPOSIT", "4200.00", "Salary", "Payroll - Northwind Inc"),
            (27, checking, "WITHDRAWAL", "1450.00", "Rent", "Monthly rent"),
            (25, checking, "WITHDRAWAL", "58.30", "Groceries", "Whole Foods"),
            (22, checking, "WITHDRAWAL", "145.00", "Utilities", "Electric & gas"),
            (20, business, "WITHDRAWAL", "89.00", "Software & Subscriptions", "Design tools"),
            (18, checking, "WITHDRAWAL", "29.75", "Transport", "Rideshare"),
            (15, savings, "DEPOSIT", "600.00", "Transfer", "Monthly savings transfer"),
            (14, checking, "WITHDRAWAL", "600.00", "Transfer", "To High-Yield Savings"),
            (12, checking, "WITHDRAWAL", "63.40", "Dining Out", "Sushi night"),
            (9, business, "DEPOSIT", "1800.00", "Freelance Income", "Invoice payment - Globex"),
            (7, checking, "WITHDRAWAL", "95.00", "Entertainment", "Streaming + movies"),
            (4, checking, "WITHDRAWAL", "51.20", "Groceries", "Trader Joe's"),
            (2, checking, "DEPOSIT", "150.00", "Freelance Income", "Side project payout"),
            (1, savings, "DEPOSIT", "25.10", "Transfer", "Interest earned"),
        ]

        for days_ago, account, kind, amount, cat_name, description in activity:
            tx = account.apply_transaction(
                amount=Decimal(amount),
                kind=getattr(Transaction.Kind, kind),
                description=description,
                category=categories[cat_name],
            )
            Transaction.objects.filter(pk=tx.pk).update(created_at=now - timedelta(days=days_ago))

        Invoice.objects.bulk_create(
            [
                Invoice(
                    issuer=user, client_name="Acme Co", client_email="ap@acme.example",
                    amount=Decimal("3200.00"), status=Invoice.Status.PAID,
                    due_date=now.date() - timedelta(days=33),
                ),
                Invoice(
                    issuer=user, client_name="Globex Corporation", client_email="payables@globex.example",
                    amount=Decimal("1800.00"), status=Invoice.Status.PAID,
                    due_date=now.date() - timedelta(days=9),
                ),
                Invoice(
                    issuer=user, client_name="Initech", client_email="finance@initech.example",
                    amount=Decimal("950.00"), status=Invoice.Status.SENT,
                    due_date=now.date() + timedelta(days=10),
                ),
                Invoice(
                    issuer=user, client_name="Hooli", client_email="ap@hooli.example",
                    amount=Decimal("2400.00"), status=Invoice.Status.OVERDUE,
                    due_date=now.date() - timedelta(days=5),
                ),
                Invoice(
                    issuer=user, client_name="Stark Industries", client_email="procurement@stark.example",
                    amount=Decimal("5000.00"), status=Invoice.Status.DRAFT,
                    due_date=now.date() + timedelta(days=30),
                ),
            ]
        )

        Budget.objects.bulk_create(
            [
                Budget(owner=user, category=categories["Groceries"], monthly_limit=Decimal("400.00")),
                Budget(owner=user, category=categories["Dining Out"], monthly_limit=Decimal("150.00")),
                Budget(owner=user, category=categories["Entertainment"], monthly_limit=Decimal("120.00")),
            ]
        )

        checking.refresh_from_db()
        savings.refresh_from_db()
        business.refresh_from_db()

        self.stdout.write(self.style.SUCCESS("Seeded demo user 'demo' / 'demopass123'"))
        self.stdout.write(f"  Everyday Checking: ${checking.balance}")
        self.stdout.write(f"  High-Yield Savings: ${savings.balance}")
        self.stdout.write(f"  Business Ops: ${business.balance}")
        self.stdout.write(f"  {Transaction.objects.filter(account__owner=user).count()} transactions, "
                           f"{Invoice.objects.filter(issuer=user).count()} invoices, "
                           f"{Budget.objects.filter(owner=user).count()} budgets")
