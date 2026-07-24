from django.contrib import admin

from .models import Account, Budget, Category, Invoice, Transaction


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "account_type", "balance", "currency")
    list_filter = ("account_type", "currency")
    search_fields = ("name", "owner__username")


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("account", "kind", "amount", "category", "created_at")
    list_filter = ("kind", "category")
    # Transactions are append-only (see Transaction.save()), so staff
    # should never be able to edit history from the admin either.
    readonly_fields = [f.name for f in Transaction._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("id", "issuer", "client_name", "amount", "status", "due_date")
    list_filter = ("status",)
    actions = ["mark_selected_paid"]

    @admin.action(description="Mark selected invoices as paid")
    def mark_selected_paid(self, request, queryset):
        for invoice in queryset:
            invoice.mark_paid()


admin.site.register(Category)
admin.site.register(Budget)
