"""Recurring-issue detection with TF-IDF + cosine similarity.

How it works (the part you will explain):
  1. TF-IDF turns each complaint's text into a vector of word weights.
     Words that are rare across all complaints get a higher weight.
  2. Cosine similarity measures the angle between two vectors:
     1.0 = same wording, 0.0 = no words in common.
  3. Complaints in the same category whose similarity passes a threshold are
     linked, and linked complaints form a group.
  4. A group is reported only if it spans at least 2 different customers and
     has at least 3 complaints.

Limitation: TF-IDF matches WORDS, not meaning. "Payment failed" and "money
deducted but order missing" share few words, so some related complaints are
missed. Neural embeddings would do better; TF-IDF keeps everything local,
simple and explainable.

Permissions: this function only analyses the queryset it is given. The view
passes visible_tickets(user), so an agent only gets groups made from their own
requests.
"""
from collections import defaultdict

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from tickets.models import Ticket

# Chosen by comparing thresholds 0.10 / 0.15 / 0.20 on the demo dataset only:
# 0.10 chained unrelated requests together, 0.20 missed real group members.
# That is tuning on the same data it is demonstrated on, so treat it as a
# reasonable starting point, not a validated value.
SIMILARITY_THRESHOLD = 0.15
MIN_GROUP_SIZE = 3
MIN_CUSTOMERS = 2
MAX_TICKETS = 500             # keep the similarity matrix small (500x500)


def _text(ticket):
    return f"{ticket.subject}. {ticket.description}"


def _connected_groups(n, links):
    """Union-find: merge indexes that are linked into groups."""
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in links:
        parent[find(a)] = find(b)
    groups = defaultdict(list)
    for i in range(n):
        groups[find(i)].append(i)
    return list(groups.values())


def find_recurring_issues(tickets, threshold=SIMILARITY_THRESHOLD):
    """`tickets`: an already-permission-scoped queryset. Only UNRESOLVED
    requests are compared (resolved ones are no longer an active problem)."""
    candidates = list(
        tickets.filter(status__in=Ticket.OPEN_STATUSES)
        .select_related("customer")
        .order_by("-created_at")[:MAX_TICKETS]
    )

    if len(candidates) < MIN_GROUP_SIZE:
        return []

    # ONE vectorizer for all open complaints, so word rarity (IDF) is measured
    # across everything. Fitting separately per category would down-weight the
    # very words that define a category ("payment", "order") and hide real matches.
    try:
        all_vectors = TfidfVectorizer(stop_words="english", ngram_range=(1, 2)).fit_transform(
            [_text(t) for t in candidates])
    except ValueError:        # no usable words at all
        return []
    row_of = {t.pk: i for i, t in enumerate(candidates)}

    by_category = defaultdict(list)
    for t in candidates:
        by_category[t.category].append(t)

    issues = []
    for category, items in by_category.items():
        if len(items) < MIN_GROUP_SIZE:
            continue
        # ...but only complaints in the SAME category are compared with each other.
        sim = cosine_similarity(all_vectors[[row_of[t.pk] for t in items]])
        links = [(i, j) for i in range(len(items)) for j in range(i + 1, len(items))
                 if sim[i][j] >= threshold]

        for group in _connected_groups(len(items), links):
            members = [items[i] for i in group]
            customers = {t.customer_id for t in members}
            if len(members) < MIN_GROUP_SIZE or len(customers) < MIN_CUSTOMERS:
                continue
            issues.append({
                "category": category,
                "category_label": Ticket.Category(category).label,
                "count": len(members),
                "customer_count": len(customers),
                "tickets": sorted(members, key=lambda t: t.created_at),
                # Wording is deliberately cautious: similar text is not proof of a shared cause.
                "suggestion": (
                    f"{len(members)} unresolved {Ticket.Category(category).label.lower()} "
                    f"requests from {len(customers)} customers use similar wording. "
                    "They may share a common cause - consider having a manager review "
                    "them together. Similarity alone does not prove a common root cause."
                ),
            })
    return sorted(issues, key=lambda i: -i["count"])
