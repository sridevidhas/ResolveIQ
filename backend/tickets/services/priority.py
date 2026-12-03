"""Explainable priority engine - plain Python rules, no LLM.

Each rule adds points and records a human-readable reason. The total score
maps to a level. The reasons are stored on the ticket and shown in the UI,
so anyone can see exactly why a request got its priority.
"""
from datetime import timedelta

from django.utils import timezone

from .sla import AT_RISK_HOURS

# ---- The rules, as data at the top of the file so they are easy to explain --
SEVERITY_POINTS = {"critical": 40, "high": 30, "medium": 15, "low": 5}
IMPACT_POINTS = {"high": 20, "medium": 10, "low": 0}
CATEGORY_POINTS = {"payment": 10, "outage": 10}   # revenue / availability risk
AFFECTED_RULES = [(5, 20), (2, 10)]               # (at least N customers, points)
WAITING_RULES = [(48, 15), (24, 10), (8, 5)]      # (waiting at least N hours, points)
SLA_BREACHED_POINTS = 25
SLA_AT_RISK_POINTS = 10

# score >= threshold -> level (checked from the top)
LEVEL_THRESHOLDS = [(70, "critical"), (45, "high"), (20, "medium")]


def compute_priority(ticket, now=None):
    """Returns (level, score, reasons). Works on any object with the ticket's
    fields, saved or not, so it is easy to unit-test."""
    now = now or timezone.now()
    score = 0
    reasons = []

    points = SEVERITY_POINTS[ticket.severity]
    score += points
    reasons.append(f"Severity is {ticket.severity} (+{points})")

    points = IMPACT_POINTS[ticket.business_impact]
    if points:
        score += points
        reasons.append(f"{ticket.business_impact.capitalize()} business impact (+{points})")

    points = CATEGORY_POINTS.get(ticket.category, 0)
    if points:
        label = "Payment issue" if ticket.category == "payment" else "Service outage"
        score += points
        reasons.append(f"{label} (+{points})")

    for minimum, points in AFFECTED_RULES:
        if ticket.affected_customers >= minimum:
            score += points
            reasons.append(f"{ticket.affected_customers} customers affected (+{points})")
            break

    # Time-based rules only matter while the request is unresolved.
    if ticket.is_open:
        waiting_hours = (now - ticket.created_at).total_seconds() / 3600
        for minimum, points in WAITING_RULES:
            if waiting_hours >= minimum:
                score += points
                reasons.append(f"Unresolved for {int(waiting_hours)}h (+{points})")
                break

        if ticket.sla_deadline is not None:
            if ticket.sla_deadline < now:
                score += SLA_BREACHED_POINTS
                reasons.append(f"SLA deadline exceeded (+{SLA_BREACHED_POINTS})")
            elif ticket.sla_deadline <= now + timedelta(hours=AT_RISK_HOURS):
                score += SLA_AT_RISK_POINTS
                reasons.append(f"SLA deadline within {AT_RISK_HOURS}h (+{SLA_AT_RISK_POINTS})")

    level = "low"
    for threshold, name in LEVEL_THRESHOLDS:
        if score >= threshold:
            level = name
            break
    return level, score, reasons
