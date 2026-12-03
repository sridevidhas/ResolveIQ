"""Reports and the rule-based daily briefing. Scoped like everything else:
callers pass the user, and every query starts from visible_tickets(user)."""
from datetime import timedelta

from django.db.models import Count, F, Q
from django.db.models.functions import TruncDate
from django.utils import timezone

from tickets.models import Ticket
from tickets.selectors import visible_tickets

from . import stats
from .escalation import escalation_candidates
from .similarity import find_recurring_issues
from .sla import at_risk_q, breached_q, open_q


def reports(user, days=30):
    now = timezone.now()
    since = now - timedelta(days=days)
    tickets = visible_tickets(user)

    def per_day(field):
        rows = (tickets.filter(**{f"{field}__gte": since}).annotate(day=TruncDate(field))
                .values("day").annotate(n=Count("id")).order_by("day"))
        return {r["day"].isoformat(): r["n"] for r in rows}

    created, resolved = per_day("created_at"), per_day("resolved_at")
    series = []
    for i in range(days + 1):
        day = (since + timedelta(days=i)).date().isoformat()
        series.append({"day": day, "created": created.get(day, 0), "resolved": resolved.get(day, 0)})

    done = tickets.filter(resolved_at__isnull=False)
    durations = [(r - c).total_seconds() / 3600
                 for c, r in done.values_list("created_at", "resolved_at")[:5000]]
    with_deadline = done.filter(sla_deadline__isnull=False)
    finished = with_deadline.count()
    met = with_deadline.filter(resolved_at__lte=F("sla_deadline")).count()

    return {
        "days": days,
        "series": series,
        "avg_resolution_hours": round(sum(durations) / len(durations), 1) if durations else None,
        "resolved_count": len(durations),
        "sla_compliance": {
            "finished_with_sla": finished, "met": met,
            "percent": round(100 * met / finished, 1) if finished else None,
            "open_breached_now": tickets.filter(breached_q(now)).count(),
            "open_total": tickets.filter(open_q()).count(),
        },
        "by_priority": {r["priority"]: r["n"] for r in tickets.values("priority").annotate(n=Count("id"))},
        "by_category": {r["category"]: r["n"] for r in tickets.values("category").annotate(n=Count("id"))},
        "workload": stats.workload(user),
        # Not implemented: a trend of recurring issues needs stored history of
        # past detections, which this prototype does not keep.
        "recurring_trend": None,
        "generated_at": now,
    }


def briefing(user):
    """A situation summary built ONLY from rules and live queries (no AI).
    Each item names the records it is based on."""
    now = timezone.now()
    tickets = visible_tickets(user)
    items = []

    critical = tickets.filter(open_q() & Q(priority="critical")).order_by("sla_deadline")
    if critical.exists():
        codes = [t.request_code for t in critical[:5]]
        items.append({"kind": "urgent", "title": f"{critical.count()} critical request(s) are open",
                      "detail": "Most urgent: " + ", ".join(codes), "request_codes": codes})

    breached = tickets.filter(breached_q(now))
    at_risk = tickets.filter(at_risk_q(now))
    if breached.exists() or at_risk.exists():
        codes = [t.request_code for t in breached.order_by("sla_deadline")[:5]]
        items.append({"kind": "sla", "title": f"{breached.count()} SLA breached, {at_risk.count()} due within hours",
                      "detail": "Longest overdue: " + (", ".join(codes) or "none"), "request_codes": codes})

    for group in find_recurring_issues(tickets)[:2]:
        codes = [t.request_code for t in group["tickets"]]
        items.append({"kind": "recurring",
                      "title": f"{group['count']} similar {group['category_label'].lower()} requests "
                               f"from {group['customer_count']} customers",
                      "detail": "Possibly related (similar wording only, not proven): " + ", ".join(codes[:6]),
                      "request_codes": codes})

    rows = stats.workload(user)
    if len(rows) > 1:
        average = sum(r["pending"] for r in rows) / len(rows)
        top = rows[0]
        if top["pending"] >= 5 and top["pending"] >= 1.5 * average:
            items.append({"kind": "workload",
                          "title": f"{top['name']} has {top['pending']} pending requests",
                          "detail": f"Team average is {average:.1f}. Consider rebalancing; "
                                    "see the Agent Workload page for assignment suggestions.",
                          "request_codes": []})

    flagged = escalation_candidates(tickets)
    unassigned_urgent = [f["ticket"].request_code for f in flagged
                         if f["ticket"].assigned_to_id is None and f["level"] == "urgent"]
    if unassigned_urgent:
        items.append({"kind": "action", "title": f"{len(unassigned_urgent)} urgent request(s) have no owner",
                      "detail": "Assign: " + ", ".join(unassigned_urgent[:5]),
                      "request_codes": unassigned_urgent[:5]})

    return {"items": items, "generated_at": now, "ai_generated": False,
            "note": "Generated from live database queries and fixed rules, not by an AI model."}
