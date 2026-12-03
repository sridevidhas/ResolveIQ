"""Dashboard, Risk Radar and workload numbers - all live database aggregates.

Every function takes the *user* and starts from visible_tickets(user), so an
agent only ever gets numbers about their own requests.
"""
from django.db.models import Count, Q
from django.utils import timezone

from accounts.models import User
from tickets.models import Ticket
from tickets.selectors import visible_tickets

from .sla import at_risk_q, breached_q, long_waiting_q, open_q

OPEN = Q(status__in=Ticket.OPEN_STATUSES)


def dashboard_stats(user):
    now = timezone.now()
    tickets = visible_tickets(user)

    # One query for all the headline numbers.
    totals = tickets.aggregate(
        total=Count("id"),
        open=Count("id", filter=OPEN),
        critical=Count("id", filter=OPEN & Q(priority="critical")),
        high=Count("id", filter=OPEN & Q(priority="high")),
        resolved=Count("id", filter=Q(status__in=Ticket.DONE_STATUSES)),
        sla_breached=Count("id", filter=breached_q(now)),
        sla_at_risk=Count("id", filter=at_risk_q(now)),
        unassigned=Count("id", filter=OPEN & Q(assigned_to__isnull=True)),
    )

    def grouped(field, only_open=False):
        qs = tickets.filter(OPEN) if only_open else tickets
        return {row[field]: row["n"] for row in qs.values(field).annotate(n=Count("id"))}

    return {
        **totals,
        "by_priority": grouped("priority", only_open=True),
        "by_status": grouped("status"),
        "by_category": grouped("category"),
        "workload": workload(user),
        "generated_at": now,
    }


def risk_radar(user, limit=50):
    """The five Risk Radar lists, most urgent first. Counts are exact; each list
    is capped at `limit` rows to keep the response small."""
    now = timezone.now()
    tickets = visible_tickets(user)
    sections = {
        "critical": tickets.filter(open_q() & Q(priority="critical")),
        "breached": tickets.filter(breached_q(now)),
        "at_risk": tickets.filter(at_risk_q(now)),
        "long_waiting": tickets.filter(long_waiting_q(now)),
        "unassigned": tickets.filter(open_q() & Q(assigned_to__isnull=True)),
    }
    result = {}
    for name, qs in sections.items():
        ordered = qs.order_by("sla_deadline", "created_at")
        result[name] = {"count": qs.count(), "tickets": list(ordered[:limit])}
    return result


def workload(user):
    """Per-agent workload. Managers/admins see every agent (including agents
    with no work); an agent only sees themselves, because the counts are built
    from visible_tickets."""
    now = timezone.now()
    rows = (
        visible_tickets(user)
        .filter(assigned_to__isnull=False)
        .values("assigned_to_id")
        .annotate(
            assigned=Count("id"),
            pending=Count("id", filter=OPEN),
            in_progress=Count("id", filter=Q(status="in_progress")),
            critical=Count("id", filter=OPEN & Q(priority="critical")),
            overdue=Count("id", filter=breached_q(now)),
            resolved=Count("id", filter=Q(status__in=Ticket.DONE_STATUSES)),
        )
    )
    by_agent = {r["assigned_to_id"]: r for r in rows}

    if user.role == User.Role.AGENT:
        agents = User.objects.filter(pk=user.pk)
    else:
        agents = User.objects.filter(role=User.Role.AGENT, is_active=True)

    result = []
    for agent in agents.order_by("username"):
        r = by_agent.get(agent.pk, {})
        result.append({
            "agent_id": agent.pk,
            "name": agent.display_name,
            "assigned": r.get("assigned", 0),
            "pending": r.get("pending", 0),
            "in_progress": r.get("in_progress", 0),
            "critical": r.get("critical", 0),
            "overdue": r.get("overdue", 0),
            "resolved": r.get("resolved", 0),
        })
    return sorted(result, key=lambda row: -row["pending"])
