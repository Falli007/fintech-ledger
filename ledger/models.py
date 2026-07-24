from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction


class Account(models.Model):
    """A money container owned by a user (e.g. 'Main Wallet', 'Savings').

    IMPORTANT: `balance` is a cached/denormalized total, not the source of
    truth. The source of truth is the sum of related Transaction amounts.
    We keep `balance` on the model purely so dashboards can read it without
    aggregating every transaction on every page load, and we only ever
    update it inside Account.apply_transaction() under a DB transaction so
    it can never drift from reality.
    """

    class AccountType(models.TextChoices):
        CHECKING = "CHECKING", "Checking"
        SAVINGS = "SAVINGS", "Savings"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="accounts"
    )
    name = models.CharField(max_length=100)
    account_type = models.CharField(
        max_length=20, choices=AccountType.choices, default=AccountType.CHECKING
    )
    balance = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="USD")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.owner})"

    @transaction.atomic
    def apply_transaction(self, amount, kind, description="", category=None):
        """Create a Transaction and update the cached balance atomically.

        Locking the row with select_for_update() prevents a race condition
        where two concurrent transfers read the same starting balance and
        both "succeed", silently losing one of the updates.
        """
        account = Account.objects.select_for_update().get(pk=self.pk)

        if kind == Transaction.Kind.WITHDRAWAL and amount > account.balance:
            raise ValidationError("Insufficient funds for this withdrawal.")

        signed_amount = amount if kind == Transaction.Kind.DEPOSIT else -amount
        account.balance += signed_amount
        account.save(update_fields=["balance"])

        return Transaction.objects.create(
            account=account,
            kind=kind,
            amount=amount,
            description=description,
            category=category,
        )


class Category(models.Model):
    """A spending/income category, e.g. 'Groceries', 'Salary'. Scoped per
    user so customers can build their own taxonomy without a global admin
    table getting cluttered."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="categories"
    )
    name = models.CharField(max_length=50)

    class Meta:
        verbose_name_plural = "categories"
        unique_together = ("owner", "name")

    def __str__(self):
        return self.name


class Transaction(models.Model):
    """An immutable ledger entry. Rows are never edited or deleted once
    created -- corrections happen by posting an offsetting transaction,
    exactly like real accounting systems. This keeps the audit trail
    trustworthy, which matters a lot for anything touching money."""

    class Kind(models.TextChoices):
        DEPOSIT = "DEPOSIT", "Deposit"
        WITHDRAWAL = "WITHDRAWAL", "Withdrawal"

    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="transactions")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="transactions"
    )
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.kind} {self.amount} on {self.account}"

    def save(self, *args, **kwargs):
        # Once a transaction has a primary key it has already affected the
        # account balance, so editing it after the fact would silently
        # desync balance from history. Enforce append-only at the model
        # layer as a second line of defense (views should never do this
        # either, but this guards direct ORM/admin use too).
        if self.pk is not None:
            raise ValidationError("Transactions are immutable and cannot be edited.")
        super().save(*args, **kwargs)


class Invoice(models.Model):
    """A bill issued by one user (issuer) to another party (a client, who
    may or may not be a registered user -- hence client_name/client_email
    as plain fields rather than a FK)."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SENT = "SENT", "Sent"
        PAID = "PAID", "Paid"
        OVERDUE = "OVERDUE", "Overdue"

    issuer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="invoices"
    )
    client_name = models.CharField(max_length=150)
    client_email = models.EmailField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    due_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Invoice #{self.pk} - {self.client_name} ({self.status})"

    def mark_paid(self):
        """Marks the invoice paid and deposits the amount into the issuer's
        first account, so paying an invoice is reflected in the ledger
        rather than just flipping a status flag."""
        self.status = self.Status.PAID
        self.save(update_fields=["status"])
        account = self.issuer.accounts.first()
        if account:
            account.apply_transaction(
                amount=self.amount,
                kind=Transaction.Kind.DEPOSIT,
                description=f"Payment for invoice #{self.pk}",
            )


class Budget(models.Model):
    """A monthly spending cap a user sets per category, e.g. 'Groceries:
    $400/month'. Used to power the over/under-budget indicator on the
    dashboard."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="budgets"
    )
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="budgets")
    monthly_limit = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        unique_together = ("owner", "category")

    def __str__(self):
        return f"{self.category} limit: {self.monthly_limit}"
