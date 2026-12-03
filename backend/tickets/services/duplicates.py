"""Duplicate complaint detection (review only - nothing is merged or deleted).

Two unresolved requests are 'potential duplicates' when they belong to the SAME
customer, are in the same category, and their text is very similar (TF-IDF
cosine similarity). This differs from recurring-issue detection, which looks
ACROSS customers for a shared problem.

Like every analytics service, it only sees the queryset it is given
(visible_tickets(user)), so permissions are already applied.
"""
from collections import defaultdict

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from tickets.models import Ticket

DUPLICATE_THRESHOLD = 0.35


def find_duplicates(tickets, threshold=DUPLICATE_THRESHOLD):
    """Returns [{"similarity": float, "tickets": [older, newer]}] best match first."""
    open_tickets = list(
        tickets.filter(status__in=Ticket.OPEN_STATUSES).select_related("customer")
        .order_by("created_at")[:1000]
    )
    groups = defaultdict(list)
    for t in open_tickets:
        groups[(t.customer_id, t.category)].append(t)

    pairs = []
    for items in groups.values():
        if len(items) < 2:
            continue
        matrix = TfidfVectorizer(stop_words="english", ngram_range=(1, 2)).fit_transform(
            [f"{t.subject}. {t.description}" for t in items])
        sim = cosine_similarity(matrix)
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                if sim[i][j] >= threshold:
                    pairs.append({"similarity": round(float(sim[i][j]), 2),
                                  "tickets": [items[i], items[j]]})
    return sorted(pairs, key=lambda p: -p["similarity"])
