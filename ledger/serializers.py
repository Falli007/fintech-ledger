from rest_framework import serializers

from .models import Account, Budget, Category, Invoice, Transaction


class AccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = Account
        fields = ["id", "name", "account_type", "balance", "currency", "created_at"]
        # balance is derived by apply_transaction(), never set directly via the API.
        read_only_fields = ["balance", "created_at"]


class TransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = ["id", "account", "kind", "amount", "category", "description", "created_at"]
        read_only_fields = ["created_at"]

    def create(self, validated_data):
        # Route creation through Account.apply_transaction() instead of a
        # plain Transaction.objects.create() so the account balance stays
        # in sync and insufficient-funds withdrawals are rejected.
        account = validated_data.pop("account")
        return account.apply_transaction(
            amount=validated_data["amount"],
            kind=validated_data["kind"],
            description=validated_data.get("description", ""),
            category=validated_data.get("category"),
        )


class InvoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invoice
        fields = [
            "id",
            "issuer",
            "client_name",
            "client_email",
            "amount",
            "status",
            "due_date",
            "created_at",
        ]
        read_only_fields = ["issuer", "status", "created_at"]


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name"]


class BudgetSerializer(serializers.ModelSerializer):
    class Meta:
        model = Budget
        fields = ["id", "category", "monthly_limit"]
