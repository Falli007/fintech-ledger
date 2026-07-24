from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .models import Account, Invoice, Transaction

User = get_user_model()


class AccountBalanceTests(TestCase):
    """Covers the core money-safety invariant: balance always equals the
    sum of transactions, and you can never withdraw more than you have."""

    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="pw12345!")
        self.account = Account.objects.create(owner=self.user, name="Main")

    def test_deposit_increases_balance(self):
        self.account.apply_transaction(Decimal("100.00"), Transaction.Kind.DEPOSIT)
        self.account.refresh_from_db()
        self.assertEqual(self.account.balance, Decimal("100.00"))

    def test_withdrawal_decreases_balance(self):
        self.account.apply_transaction(Decimal("100.00"), Transaction.Kind.DEPOSIT)
        self.account.apply_transaction(Decimal("40.00"), Transaction.Kind.WITHDRAWAL)
        self.account.refresh_from_db()
        self.assertEqual(self.account.balance, Decimal("60.00"))

    def test_overdraw_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.account.apply_transaction(Decimal("50.00"), Transaction.Kind.WITHDRAWAL)
        self.account.refresh_from_db()
        self.assertEqual(self.account.balance, Decimal("0.00"))

    def test_transactions_are_immutable(self):
        tx = self.account.apply_transaction(Decimal("10.00"), Transaction.Kind.DEPOSIT)
        tx.amount = Decimal("999.00")
        with self.assertRaises(ValidationError):
            tx.save()


class InvoiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="bob", password="pw12345!")
        self.account = Account.objects.create(owner=self.user, name="Business")
        self.invoice = Invoice.objects.create(
            issuer=self.user,
            client_name="Acme Co",
            client_email="ap@acme.example",
            amount=Decimal("250.00"),
            due_date="2026-08-01",
        )

    def test_mark_paid_deposits_into_account(self):
        self.invoice.mark_paid()
        self.account.refresh_from_db()
        self.assertEqual(self.invoice.status, Invoice.Status.PAID)
        self.assertEqual(self.account.balance, Decimal("250.00"))


class DashboardViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="carol", password="pw12345!")
        self.client.login(username="carol", password="pw12345!")

    def test_dashboard_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("ledger:dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_dashboard_loads_for_logged_in_user(self):
        response = self.client.get(reverse("ledger:dashboard"))
        self.assertEqual(response.status_code, 200)


class TransactionApiTests(TestCase):
    """A user must never be able to see or post to another user's account
    through the API -- this is the single most important security property
    of a fintech backend."""

    def setUp(self):
        self.owner = User.objects.create_user(username="dana", password="pw12345!")
        self.other = User.objects.create_user(username="erin", password="pw12345!")
        self.account = Account.objects.create(owner=self.owner, name="Wallet")

    def test_other_user_cannot_see_account(self):
        self.client.login(username="erin", password="pw12345!")
        response = self.client.get("/api/accounts/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"] if isinstance(response.json(), dict) else len(response.json()), 0)

    def test_owner_can_deposit_via_api(self):
        self.client.login(username="dana", password="pw12345!")
        response = self.client.post(
            "/api/transactions/",
            {"account": self.account.id, "kind": "DEPOSIT", "amount": "25.00"},
        )
        self.assertEqual(response.status_code, 201)
        self.account.refresh_from_db()
        self.assertEqual(self.account.balance, Decimal("25.00"))
