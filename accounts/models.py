from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom user for the fintech platform.

    We extend AbstractUser (instead of using django.contrib.auth.User
    directly) because fintech apps almost always need extra identity/KYC
    fields later (date of birth, verification status, etc.), and swapping
    the user model after the first migration is painful in Django.
    Starting with a custom model from day one avoids that trap.
    """

    class Role(models.TextChoices):
        CUSTOMER = "CUSTOMER", "Customer"
        STAFF = "STAFF", "Staff"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    phone_number = models.CharField(max_length=20, blank=True)
    is_verified = models.BooleanField(
        default=False,
        help_text="Whether this user has completed identity verification (KYC).",
    )

    def __str__(self):
        return self.username
