"""Per-ticket insights: related tickets, duplicates, and recommended next actions.

Everything here works on a queryset the caller has ALREADY scoped with
visible_tickets(user). Recommendations are suggestions only - nothing changes a
ticket until an employee confirms an action in the UI.
"""
from django.utils import timezone
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from tickets.models import Ticket

from .escalation import escalation_flags

RELATED_THRESHOLD = 0.12
DUPLICATE_THRESHOLD = 0.35
POOL_SIZE = 500


def related_tickets(ticket, visible_qs, limit=5):
    """Returns (related, duplicates). Both are lists of
    {"ticket", "similarity", "same_customer"}.
      duplicates = same customer and category, very similar text
      related    = other unresolved tickets with similar text (any customer)"""
    pool = list(visible_qs.exclude(pk=ticket.pk).filter(status__in=Ticket.OPEN_STATUSES)
                .select_related("customer", "assigned_to").order_by("-created_at")[:POOL_SIZE])
    if not pool:
        return [], []
    texts = [f"{t.subject}. {t.description}" for t in pool] + [f"{ticket.subject}. {ticket.description}"]
    try:
        matrix = TfidfVectorizer(stop_words="english", ngram_range=(1, 2)).fit_transform(texts)
    except ValueError:
        return [], []
    scores = cosine_similarity(matrix[-1], matrix[:-1])[0]

    related, duplicates = [], []
    for t, s in sorted(zip(pool, scores), key=lambda p: -p[1]):
        if s < RELATED_THRESHOLD:
            break
        row = {"ticket": t, "similarity": round(float(s), 2),
               "same_customer": t.customer_id == ticket.customer_id}
        if row["same_customer"] and t.category == ticket.category and s >= DUPLICATE_THRESHOLD:
            duplicates.append(row)
        elif len(related) < limit:
            related.append(row)
    return related, duplicates


def next_actions(ticket, related=(), now=None):
    """Rule-based suggestions: [{"code", "label", "reason"}], most important first."""
    now = now or timezone.now()
    actions = []
    if ticket.status == Ticket.Status.RESOLVED:
        actions.append({"code": "close", "label": "Close the request",
                        "reason": "It is resolved. Close it once the customer has confirmed."})
    if not ticket.is_open:
        return actions

    flags = escalation_flags(ticket, now)
    if flags:
        actions.append({"code": "escalate", "label": "Escalate to a manager",
                        "reason": "; ".join(dict.fromkeys(reason for _, reason in flags))})
    if ticket.assigned_to_id is None:
        actions.append({"code": "assign", "label": "Assign to an agent",
                        "reason": "Nobody owns this request yet."})
    if ticket.status == Ticket.Status.WAITING_CUSTOMER:
        waited = int((now - ticket.updated_at).total_seconds() // 3600)
        actions.append({"code": "follow_up", "label": "Follow up with the customer",
                        "reason": f"Waiting for the customer; last updated {waited}h ago."})
    others = [r for r in related if not r["same_customer"]]
    if len(others) >= 2:
        actions.append({"code": "review_related", "label": "Review related complaints together",
                        "reason": f"{len(others)} unresolved requests from other customers use similar "
                                  "wording. This may indicate a shared cause (not proven)."})
    if ticket.reopen_count:
        actions.append({"code": "review_history", "label": "Review the previous resolution",
                        "reason": f"Reopened {ticket.reopen_count} time(s)."})
    return actions
