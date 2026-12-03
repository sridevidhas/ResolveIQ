from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom user with a role. Defined before the first migration so that
    AUTH_USER_MODEL = "accounts.User" is correct from day one."""

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        MANAGER = "manager", "Support Manager"
        AGENT = "agent", "Support Agent"

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.AGENT)

    def save(self, *args, **kwargs):
        # `createsuperuser` should always produce an admin.
        if self.is_superuser:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    @property
    def display_name(self):
        return self.get_full_name() or self.username
