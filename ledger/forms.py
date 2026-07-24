from django import forms

from .models import Account, Invoice, Transaction


class TransactionForm(forms.ModelForm):
    """Only exposes the fields a customer should fill in; `account` is
    injected in the view from the URL so users cannot post a transaction
    against an account they don't own."""

    class Meta:
        model = Transaction
        fields = ["kind", "amount", "category", "description"]

    def __init__(self, *args, account: Account, **kwargs):
        super().__init__(*args, **kwargs)
        self.account = account
        self.fields["category"].queryset = account.owner.categories.all()

    def save(self, commit=True):
        return self.account.apply_transaction(
            amount=self.cleaned_data["amount"],
            kind=self.cleaned_data["kind"],
            description=self.cleaned_data.get("description", ""),
            category=self.cleaned_data.get("category"),
        )


class InvoiceForm(forms.ModelForm):
    class Meta:
        model = Invoice
        fields = ["client_name", "client_email", "amount", "due_date"]
        widgets = {"due_date": forms.DateInput(attrs={"type": "date"})}
