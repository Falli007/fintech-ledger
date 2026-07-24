from rest_framework.routers import DefaultRouter

from .api_views import AccountViewSet, BudgetViewSet, CategoryViewSet, InvoiceViewSet, TransactionViewSet

router = DefaultRouter()
router.register("accounts", AccountViewSet, basename="account")
router.register("transactions", TransactionViewSet, basename="transaction")
router.register("invoices", InvoiceViewSet, basename="invoice")
router.register("categories", CategoryViewSet, basename="category")
router.register("budgets", BudgetViewSet, basename="budget")

urlpatterns = router.urls
