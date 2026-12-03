"""Retrieval for free-text questions: TF-IDF + cosine similarity, computed
at request time over live database rows (no stored index, so nothing can go
stale). Ticket retrieval starts from visible_tickets(user), so the user's
permissions are applied BEFORE anything is compared or returned."""
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from tickets.selectors import visible_tickets

from .models import KnowledgeArticle

MIN_SCORE = 0.08
MAX_TICKETS = 500


def _rank(query, texts, limit):
    """[(index, score)] of the texts most similar to the query."""
    if not texts or not query.strip():
        return []
    try:
        vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        matrix = vec.fit_transform(texts + [query])
    except ValueError:      # e.g. the query contains only stop words
        return []
    scores = cosine_similarity(matrix[-1], matrix[:-1])[0]
    ranked = sorted(enumerate(scores), key=lambda p: -p[1])
    return [(i, float(s)) for i, s in ranked[:limit] if s >= MIN_SCORE]


def search_knowledge(query, limit=2):
    articles = list(KnowledgeArticle.objects.all())
    texts = [f"{a.title}. {a.tags}. {a.content}" for a in articles]
    return [(articles[i], s) for i, s in _rank(query, texts, limit)]


def similar_tickets(user, query, limit=5):
    tickets = list(visible_tickets(user).order_by("-created_at")[:MAX_TICKETS])
    texts = [f"{t.subject}. {t.description}" for t in tickets]
    return [(tickets[i], s) for i, s in _rank(query, texts, limit)]
