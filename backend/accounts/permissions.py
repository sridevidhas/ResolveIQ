"""Reusable DRF permission classes. These check the ROLE only.
Which *records* a user may see is decided by tickets/selectors.py."""
from rest_framework.permissions import BasePermission

from .models import User


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.role == User.Role.ADMIN)


class IsManagerOrAdmin(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(
            u and u.is_authenticated and u.role in (User.Role.ADMIN, User.Role.MANAGER)
        )
