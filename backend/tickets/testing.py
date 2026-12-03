"""Small fixtures shared by the test suites (not a test module itself)."""
from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from customers.models import Customer
from tickets.models import Ticket
from tickets.services.lifecycle import apply_priority

PASSWORD = "Test-pass-12345"


def make_user(username, role, **kw):
    return User.objects.create_user(username=username, password=PASSWORD, role=role,
                                    email=f"{username}@example.com", **kw)


def make_customer(code, name=None, **kw):
    return Customer.objects.create(customer_id=code, name=name or f"Customer {code}", **kw)


def make_ticket(customer, agent=None, *, age_h=1, due_h=24, status="open", category="general",
                severity="medium", impact="low", affected=1, subject="Subject",
                description="Description", resolution="", **kw):
    """Create a ticket with a precise age and SLA deadline (priority is computed)."""
    now = timezone.now()
    t = Ticket(customer=customer, assigned_to=agent, status=status, category=category,
               severity=severity, business_impact=impact, affected_customers=affected,
               subject=subject, description=description, resolution=resolution,
               created_at=now - timedelta(hours=age_h),
               sla_deadline=now + timedelta(hours=due_h), **kw)
    apply_priority(t, now, include_finished=True)
    t.save()
    return t


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)   # skips the JWT step; login itself is tested separately
    return c


def results(response):
    """List items of a paginated or plain response."""
    data = response.data
    return data["results"] if isinstance(data, dict) and "results" in data else data
