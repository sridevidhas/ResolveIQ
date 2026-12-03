"""THE access-control rules for ticket data.

Every endpoint that returns ticket data - request list, customer pages,
Customer 360, dashboard, SLA radar, workload, recurring issues and the AI
assistant - must start from visible_tickets(user) or visible_customers(user).
Nothing else is allowed to query Ticket directly for a user-facing result.
That is how an agent is prevented from reaching another agent's records
through "some other endpoint".
"""
from accounts.models import User
from customers.models import Customer

from .models import Ticket


def visible_tickets(user):
    qs = Ticket.objects.select_related("customer", "assigned_to")
    if not user or not user.is_authenticated or not user.is_active:
        return qs.none()
    if user.role in (User.Role.ADMIN, User.Role.MANAGER):
        return qs                           # whole support operation
    if user.role == User.Role.AGENT:
        return qs.filter(assigned_to=user)  # only their own requests
    return qs.none()                        # unknown role -> nothing


def visible_customers(user):
    """A customer is visible if the user may see at least one of their tickets
    (derived from visible_tickets, so there is only one rule to maintain)."""
    if user and user.is_authenticated and user.role in (User.Role.ADMIN, User.Role.MANAGER):
        return Customer.objects.all()
    return Customer.objects.filter(pk__in=visible_tickets(user).values("customer_id"))
