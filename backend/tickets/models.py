from django.conf import settings
from django.db import models
from django.utils import timezone

from customers.models import Customer


class SLAPolicy(models.Model):
    """Configurable SLA target per priority (admins can edit these rows).
    If a row is missing, services/sla.py falls back to sensible defaults."""
    priority = models.CharField(max_length=10, unique=True)
    hours = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.priority}: {self.hours}h"


class Ticket(models.Model):
    """A customer support request. (Called 'Ticket' in code, 'request' in the UI.)"""

    class Category(models.TextChoices):
        PAYMENT = "payment", "Payment"
        LOGIN = "login", "Login and authentication"
        TECHNICAL = "technical", "Technical issue"
        BILLING = "billing", "Billing"
        ACCOUNT_ACCESS = "account_access", "Account access"
        OUTAGE = "outage", "Service outage"
        GENERAL = "general", "General enquiry"

    class Severity(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    class Impact(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"

    class Priority(models.TextChoices):
        CRITICAL = "critical", "Critical"
        HIGH = "high", "High"
        MEDIUM = "medium", "Medium"
        LOW = "low", "Low"

    class Status(models.TextChoices):
        NEW = "new", "New"
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In Progress"
        WAITING_CUSTOMER = "waiting_customer", "Waiting for Customer"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    # "Unresolved" vs "finished" - used by every filter, stat and rule.
    OPEN_STATUSES = ["new", "open", "in_progress", "waiting_customer"]
    DONE_STATUSES = ["resolved", "closed"]

    # Business ID shown to employees, e.g. "REQ-1021". Unique -> safe re-imports.
    request_code = models.CharField(max_length=20, unique=True, blank=True)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="tickets")
    subject = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.GENERAL)

    # Inputs to the priority engine
    severity = models.CharField(max_length=10, choices=Severity.choices, default=Severity.MEDIUM)
    business_impact = models.CharField(max_length=10, choices=Impact.choices, default=Impact.LOW)
    affected_customers = models.PositiveIntegerField(default=1)

    # Output of the priority engine (+ the explanation)
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.LOW)
    priority_score = models.PositiveIntegerField(default=0)
    priority_reasons = models.JSONField(default=list, blank=True)
    priority_overridden = models.BooleanField(default=False)  # manual override stops auto-recalc

    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="assigned_tickets")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW)
    sla_deadline = models.DateTimeField(null=True, blank=True)
    resolution = models.TextField(blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    reopen_count = models.PositiveIntegerField(default=0)

    # default=timezone.now (not auto_now_add) so imports can set historical dates
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        # Indexes for the filters/dashboard queries used most often
        indexes = [
            models.Index(fields=["status", "priority"]),
            models.Index(fields=["assigned_to", "status"]),
            models.Index(fields=["customer", "status"]),
            models.Index(fields=["sla_deadline"]),
            models.Index(fields=["category", "status"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"{self.request_code} {self.subject}"

    @property
    def is_open(self):
        return self.status in self.OPEN_STATUSES

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.request_code:
            # Generated from the primary key, e.g. pk 21 -> REQ-1021
            self.request_code = f"REQ-{1000 + self.pk}"
            super().save(update_fields=["request_code"])
