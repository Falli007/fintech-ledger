from django.urls import path

from . import views

app_name = "ledger"

urlpatterns = [
    path("", views.DashboardView.as_view(), name="dashboard"),
    path(
        "accounts/<int:account_id>/transactions/",
        views.TransactionListView.as_view(),
        name="transaction-list",
    ),
    path(
        "accounts/<int:account_id>/transactions/new/",
        views.TransactionCreateView.as_view(),
        name="transaction-create",
    ),
    path("invoices/", views.InvoiceListView.as_view(), name="invoice-list"),
    path("invoices/new/", views.InvoiceCreateView.as_view(), name="invoice-create"),
    path("invoices/<int:pk>/mark-paid/", views.InvoiceMarkPaidView.as_view(), name="invoice-mark-paid"),
]
