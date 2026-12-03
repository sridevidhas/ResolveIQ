"""Request lifecycle: every change to a ticket goes through one of these
functions. Each one validates the business rule, saves, and writes the audit
trail - so views stay thin and no change can skip the audit log.

Role checks (who may call what) live in the views; the rules about what is a
VALID change live here.
"""
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from audit.models import AuditLog
from audit.services import log_action

from tickets.models import Ticket

from .priority import compute_priority
from .sla import deadline_for, get_sla_hours

S = Ticket.Status


class LifecycleError(ValueError):
    """A business-rule violation. Views turn this into an HTTP 400."""


def _log(user, action, ticket, details):
    log_action(user, action, "ticket", ticket.pk, details)


def apply_priority(ticket, now=None, include_finished=False):
    """(Re)calculate priority + reasons on the ticket object (does not save).
    Skips manually overridden tickets, and finished tickets unless
    include_finished is set (used once, when importing). Returns True if the
    priority level changed."""
    if ticket.priority_overridden or (not ticket.is_open and not include_finished):
        return False
    level, score, reasons = compute_priority(ticket, now)
    changed = level != ticket.priority
    ticket.priority, ticket.priority_score, ticket.priority_reasons = level, score, reasons
    return changed


@transaction.atomic
def create_ticket(user, customer, subject, description, category, severity,
                  business_impact="low", affected_customers=1, assigned_to=None):
    if user.role == User.Role.AGENT and assigned_to is None:
        assigned_to = user   # an agent must be able to see what they create
    ticket = Ticket(customer=customer, subject=subject, description=description,
                    category=category, severity=severity,
                    business_impact=business_impact,
                    affected_customers=affected_customers,
                    assigned_to=assigned_to, status=S.NEW)
    # SLA depends on priority, priority (partly) on SLA: compute the base
    # priority first, set the deadline from it, then recompute with the deadline.
    apply_priority(ticket)
    ticket.sla_deadline = deadline_for(ticket.priority, ticket.created_at)
    apply_priority(ticket)
    ticket.save()
    _log(user, AuditLog.Action.CREATED, ticket,
         {"priority": ticket.priority, "reasons": ticket.priority_reasons,
          "assigned_to": assigned_to.username if assigned_to else None})
    return ticket


@transaction.atomic
def update_details(ticket, user, changes):
    """Edit descriptive fields, then re-run the priority rules."""
    before = {f: getattr(ticket, f) for f in changes}
    for field, value in changes.items():
        setattr(ticket, field, value)
    old_priority = ticket.priority
    apply_priority(ticket)
    ticket.save()
    diff = {f: [str(before[f]), str(v)] for f, v in changes.items() if before[f] != v}
    if diff:
        _log(user, AuditLog.Action.UPDATED, ticket, {"changes": diff})
    if ticket.priority != old_priority:
        _log(user, AuditLog.Action.PRIORITY_CHANGED, ticket,
             {"from": old_priority, "to": ticket.priority, "reasons": ticket.priority_reasons})
    return ticket


@transaction.atomic
def change_status(ticket, user, new_status, resolution=""):
    old = ticket.status
    if new_status not in Ticket.Status.values:
        raise LifecycleError("Unknown status.")
    if new_status == old:
        raise LifecycleError(f"Request is already {old}.")
    if old == S.CLOSED:
        raise LifecycleError("Closed requests can only be reopened.")
    if old == S.RESOLVED and new_status != S.CLOSED:
        raise LifecycleError("A resolved request can be closed or reopened.")

    details = {"from": old, "to": new_status}
    if new_status == S.RESOLVED:
        resolution = (resolution or ticket.resolution).strip()
        if not resolution:
            raise LifecycleError("Resolution details are required to resolve a request.")
        ticket.resolution = resolution
        ticket.resolved_at = timezone.now()
        details["resolution"] = resolution

    ticket.status = new_status
    ticket.save()
    _log(user, AuditLog.Action.STATUS_CHANGED, ticket, details)
    return ticket


@transaction.atomic
def assign_ticket(ticket, user, assignee):
    if assignee is not None and (assignee.role != User.Role.AGENT or not assignee.is_active):
        raise LifecycleError("Requests can only be assigned to active support agents.")
    old = ticket.assigned_to
    if old == assignee:
        raise LifecycleError("Request is already assigned to that employee.")
    ticket.assigned_to = assignee
    ticket.save()
    _log(user, AuditLog.Action.ASSIGNED, ticket,
         {"from": old.username if old else None,
          "to": assignee.username if assignee else None})
    return ticket


@transaction.atomic
def override_priority(ticket, user, new_priority, reason):
    reason = (reason or "").strip()
    if not reason:
        raise LifecycleError("A reason is required to override the priority.")
    if new_priority not in Ticket.Priority.values:
        raise LifecycleError("Unknown priority.")
    old = ticket.priority
    ticket.priority = new_priority
    ticket.priority_overridden = True
    ticket.priority_reasons = [f"Manually set to {new_priority} by {user.display_name}: {reason}"]
    ticket.save()
    _log(user, AuditLog.Action.PRIORITY_OVERRIDDEN, ticket,
         {"from": old, "to": new_priority, "reason": reason})
    return ticket


def add_note(ticket, user, text):
    text = (text or "").strip()
    if not text:
        raise LifecycleError("Note text is required.")
    _log(user, AuditLog.Action.NOTE_ADDED, ticket, {"text": text})
    Ticket.objects.filter(pk=ticket.pk).update(updated_at=timezone.now())


@transaction.atomic
def reopen_ticket(ticket, user, reason):
    if ticket.status not in Ticket.DONE_STATUSES:
        raise LifecycleError("Only resolved or closed requests can be reopened.")
    reason = (reason or "").strip()
    if not reason:
        raise LifecycleError("A reason is required to reopen a request.")
    now = timezone.now()
    ticket.status = S.OPEN
    ticket.resolved_at = None
    ticket.reopen_count += 1
    apply_priority(ticket, now)
    ticket.sla_deadline = deadline_for(ticket.priority, now, get_sla_hours())  # fresh SLA clock
    ticket.save()
    _log(user, AuditLog.Action.REOPENED, ticket, {"reason": reason})
    return ticket
