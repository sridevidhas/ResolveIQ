"""SLA rules. One place defines what 'breached', 'at risk' and 'waiting too
long' mean, both for single tickets (Python) and for database queries (ORM),
so the dashboard, Risk Radar and AI assistant always agree."""
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from tickets.models import SLAPolicy, Ticket

# Defaults, used when an admin has not configured a row in SLAPolicy.
DEFAULT_SLA_HOURS = {"critical": 2, "high": 8, "medium": 24, "low": 48}
AT_RISK_HOURS = 4          # "approaching" = deadline within the next 4 hours
LONG_WAITING_HOURS = 48    # unresolved for longer than this = "waiting too long"


def get_sla_hours():
    """{priority: hours}, configured values override the defaults (1 query)."""
    hours = dict(DEFAULT_SLA_HOURS)
    hours.update({p.priority: p.hours for p in SLAPolicy.objects.all()})
    return hours


def deadline_for(priority, start, sla_hours=None):
    sla_hours = sla_hours or get_sla_hours()
    return start + timedelta(hours=sla_hours[priority])


def _format_duration(seconds):
    seconds = abs(int(seconds))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"


def sla_info(ticket, now=None):
    """SLA state of one ticket: breached / at_risk / on_track / met / none."""
    now = now or timezone.now()
    if not ticket.is_open:
        return {"state": "met", "seconds_remaining": None, "label": "Finished"}
    if ticket.sla_deadline is None:
        return {"state": "none", "seconds_remaining": None, "label": "No SLA"}
    remaining = (ticket.sla_deadline - now).total_seconds()
    if remaining < 0:
        state, label = "breached", f"Overdue by {_format_duration(remaining)}"
    elif remaining <= AT_RISK_HOURS * 3600:
        state, label = "at_risk", f"{_format_duration(remaining)} remaining"
    else:
        state, label = "on_track", f"{_format_duration(remaining)} remaining"
    return {"state": state, "seconds_remaining": int(remaining), "label": label}


# ---- The same rules as ORM filters (used on whole querysets) --------------
def open_q():
    return Q(status__in=Ticket.OPEN_STATUSES)


def breached_q(now=None):
    now = now or timezone.now()
    return open_q() & Q(sla_deadline__lt=now)


def at_risk_q(now=None):
    now = now or timezone.now()
    return open_q() & Q(sla_deadline__gte=now,
                        sla_deadline__lte=now + timedelta(hours=AT_RISK_HOURS))


def on_track_q(now=None):
    """Open and comfortably inside the SLA (more than AT_RISK_HOURS left)."""
    now = now or timezone.now()
    return open_q() & Q(sla_deadline__gt=now + timedelta(hours=AT_RISK_HOURS))


def long_waiting_q(now=None):
    now = now or timezone.now()
    return open_q() & Q(created_at__lt=now - timedelta(hours=LONG_WAITING_HOURS))
