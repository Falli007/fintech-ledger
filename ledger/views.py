from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, TemplateView

from .forms import InvoiceForm, TransactionForm
from .models import Account, Invoice, Transaction


class DashboardView(LoginRequiredMixin, TemplateView):
    """The landing page after login: total balance across accounts plus
    the most recent activity, so a user sees their financial position at
    a glance without navigating anywhere."""

    template_name = "ledger/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        accounts = Account.objects.filter(owner=self.request.user)
        context["accounts"] = accounts
        context["total_balance"] = sum((a.balance for a in accounts), start=0)
        context["recent_transactions"] = Transaction.objects.filter(
            account__owner=self.request.user
        )[:10]
        return context


class TransactionListView(LoginRequiredMixin, ListView):
    """Full transaction history for a single account (append-only ledger),
    scoped to the owning user via get_queryset so URL-guessing another
    account's id 404s instead of leaking data."""

    model = Transaction
    template_name = "ledger/transaction_list.html"
    context_object_name = "transactions"
    paginate_by = 25

    def get_queryset(self):
        self.account = get_object_or_404(
            Account, pk=self.kwargs["account_id"], owner=self.request.user
        )
        return self.account.transactions.all()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["account"] = self.account
        return context


class TransactionCreateView(LoginRequiredMixin, CreateView):
    form_class = TransactionForm
    template_name = "ledger/transaction_form.html"

    def dispatch(self, request, *args, **kwargs):
        self.account = get_object_or_404(
            Account, pk=self.kwargs["account_id"], owner=request.user
        )
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["account"] = self.account
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["account"] = self.account
        return context

    def get_success_url(self):
        return reverse_lazy("ledger:transaction-list", args=[self.account.pk])


class InvoiceListView(LoginRequiredMixin, ListView):
    template_name = "ledger/invoice_list.html"
    context_object_name = "invoices"

    def get_queryset(self):
        return Invoice.objects.filter(issuer=self.request.user)


class InvoiceCreateView(LoginRequiredMixin, CreateView):
    form_class = InvoiceForm
    template_name = "ledger/invoice_form.html"
    success_url = reverse_lazy("ledger:invoice-list")

    def form_valid(self, form):
        form.instance.issuer = self.request.user
        return super().form_valid(form)


class InvoiceMarkPaidView(LoginRequiredMixin, TemplateView):
    """Plain view (not a DeleteView/UpdateView) because "marking paid" is a
    domain action with side effects (it posts a ledger transaction), not a
    generic field update -- modeling it as its own endpoint keeps that
    business logic out of the form layer."""

    def post(self, request, pk):
        invoice = get_object_or_404(Invoice, pk=pk, issuer=request.user)
        invoice.mark_paid()
        return redirect("ledger:invoice-list")
