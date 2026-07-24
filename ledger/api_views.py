from rest_framework import permissions, viewsets

from .models import Account, Budget, Category, Invoice, Transaction
from .serializers import (
    AccountSerializer,
    BudgetSerializer,
    CategorySerializer,
    InvoiceSerializer,
    TransactionSerializer,
)


class OwnedByUserViewSet(viewsets.ModelViewSet):
    """Base viewset that scopes every query to the logged-in user.

    Centralizing this here means every fintech endpoint below is
    automatically private-by-default -- a customer can never list or
    fetch another customer's accounts/transactions/invoices by guessing
    an ID, which is a baseline requirement for any real money app.
    """

    permission_classes = [permissions.IsAuthenticated]
    owner_field = "owner"

    def get_queryset(self):
        return self.queryset.filter(**{self.owner_field: self.request.user})

    def perform_create(self, serializer):
        serializer.save(**{self.owner_field: self.request.user})


class AccountViewSet(OwnedByUserViewSet):
    queryset = Account.objects.all()
    serializer_class = AccountSerializer


class CategoryViewSet(OwnedByUserViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer


class BudgetViewSet(OwnedByUserViewSet):
    queryset = Budget.objects.all()
    serializer_class = BudgetSerializer


class InvoiceViewSet(OwnedByUserViewSet):
    queryset = Invoice.objects.all()
    serializer_class = InvoiceSerializer
    owner_field = "issuer"


class TransactionViewSet(viewsets.ModelViewSet):
    """Transactions aren't owned directly -- they're scoped through their
    parent Account -- and they're append-only, so update/destroy are
    disabled entirely (create goes through Account.apply_transaction()
    via the serializer, list/retrieve are read-only views onto history)."""

    permission_classes = [permissions.IsAuthenticated]
    serializer_class = TransactionSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return Transaction.objects.filter(account__owner=self.request.user)
