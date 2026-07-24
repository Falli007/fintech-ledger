from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    """Reuses Django's battle-tested UserAdmin layout and adds our
    fintech-specific fields (role, phone, KYC status) to it."""

    fieldsets = UserAdmin.fieldsets + (
        ("Fintech profile", {"fields": ("role", "phone_number", "is_verified")}),
    )
    list_display = ("username", "email", "role", "is_verified", "is_staff")
    list_filter = ("role", "is_verified", "is_staff")
