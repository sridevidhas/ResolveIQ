"""Rule-based SLA escalation: FLAGS requests for manager attention.

It never changes a ticket. Rules are checked live from the same SLA logic the
dashboard uses, so there is no background job to run or go stale.
"""
from datetime import timedelta

from django.utils import timezone

from tickets.models import Ticket

from .sla import AT_RISK_HOURS

LONG_OVERDUE_HOURS = 24


def escalation_flags(ticket, now):
    """List of (level, reason) for one open ticket. level: 'urgent' | 'attention'."""
    flags = []
    deadline = ticket.sla_deadline
    breached = deadline is not None and deadline < now
    at_risk = deadline is not None and now <= deadline <= now + timedelta(hours=AT_RISK_HOURS)
    important = ticket.priority in ("critical", "high")

    if breached and important:
        flags.append(("urgent", f"SLA breached on a {ticket.priority}-priority request"))
    if breached and deadline < now - timedelta(hours=LONG_OVERDUE_HOURS):
        flags.append(("urgent", f"Overdue by more than {LONG_OVERDUE_HOURS} hours"))
    if (breached or ticket.priority == "critical") and ticket.assigned_to_id is None:
        flags.append(("urgent", "Unassigned" + (" and SLA breached" if breached else " critical request")))
    if at_risk and important:
        flags.append(("attention", f"{ticket.priority.capitalize()}-priority request approaching its SLA deadline"))
    if at_risk and ticket.assigned_to_id is None:
        flags.append(("attention", "Unassigned and approaching its SLA deadline"))
    return flags


def escalation_candidates(tickets):
    """Open tickets that match at least one rule, urgent first, then by deadline."""
    now = timezone.now()
    results = []
    for t in tickets.filter(status__in=Ticket.OPEN_STATUSES).select_related("customer", "assigned_to"):
        flags = escalation_flags(t, now)
        if flags:
            level = "urgent" if any(f[0] == "urgent" for f in flags) else "attention"
            results.append({"ticket": t, "level": level,
                            "reasons": list(dict.fromkeys(f[1] for f in flags))})
    results.sort(key=lambda r: (r["level"] != "urgent", r["ticket"].sla_deadline or now))
    return results
