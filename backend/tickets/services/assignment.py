"""Smart agent assignment: RECOMMENDS agents; a manager approves via the
normal assign endpoint. Nothing is assigned automatically.

Ranking (lowest first):
  1. current load = pending requests + overdue requests (overdue count twice)
  2. then the agent with more past requests in the same category
"""
from django.db.models import Count, Q
from django.utils import timezone

from accounts.models import User
from tickets.models import Ticket

from .sla import breached_q


def recommend_agents(ticket, limit=3):
    now = timezone.now()
    agents = User.objects.filter(role=User.Role.AGENT, is_active=True).annotate(
        pending=Count("assigned_tickets", filter=Q(assigned_tickets__status__in=Ticket.OPEN_STATUSES)),
        experience=Count("assigned_tickets", filter=Q(
            assigned_tickets__category=ticket.category,
            assigned_tickets__status__in=Ticket.DONE_STATUSES)),
    )
    overdue = {
        row["assigned_to_id"]: row["n"]
        for row in Ticket.objects.filter(breached_q(now), assigned_to__isnull=False)
        .values("assigned_to_id").annotate(n=Count("id"))
    }
    ranked = []
    for a in agents:
        od = overdue.get(a.pk, 0)
        ranked.append({
            "agent_id": a.pk, "name": a.display_name, "pending": a.pending,
            "overdue": od, "category_experience": a.experience,
            "already_assigned": ticket.assigned_to_id == a.pk,
            "_sort": (a.pending + od, -a.experience),
            "reason": (f"{a.pending} pending request(s), {od} overdue; "
                       f"{a.experience} resolved {ticket.get_category_display().lower()} request(s)"),
        })
    ranked.sort(key=lambda r: r["_sort"])
    for r in ranked:
        del r["_sort"]
    return ranked[:limit]
