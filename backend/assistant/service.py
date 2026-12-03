"""AI Support Copilot: question -> intent -> permission-scoped database query
-> deterministic answer with evidence. Claude is optional and used for ONE
thing only: summarising a single customer's history.

Flow for every question (see ask()):
  1. detect the intent with simple keyword rules (no LLM, no data sent anywhere)
  2. run the matching handler, which starts from visible_tickets(user) /
     visible_customers(user)  -> the user's permissions are applied first
  3. build the answer text from the real rows (nothing is invented)
  4. log the query to the audit trail
"""
import re
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from audit.models import AuditLog
from audit.services import log_action
from tickets.models import Ticket
from tickets.selectors import visible_customers, visible_tickets
from tickets.services import stats
from tickets.services.duplicates import find_duplicates
from tickets.services.similarity import find_recurring_issues
from tickets.services.sla import at_risk_q, breached_q, long_waiting_q, open_q, sla_info

from . import llm
from .privacy import external_ai_allowed, mask_pii
from .retrieval import search_knowledge, similar_tickets

MAX_LISTED = 10
CUSTOMER_RE = re.compile(r"\bC\d{3,}\b", re.IGNORECASE)
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "seven": 7}
CATEGORY_WORDS = {"payment": "payment", "login": "login", "log in": "login",
                  "billing": "billing", "outage": "outage", "technical": "technical",
                  "account access": "account_access"}
SUPPORTED = [
    "Which requests need immediate attention?",
    "Show all critical requests.",
    "Which requests have breached their SLA?",
    "Which requests are at risk of breaching their SLA?",
    "What are the unresolved requests for customer C102?",
    "Which requests have been waiting for more than two days?",
    "Are there any open payment-related complaints?",
    "Which support agent has the highest workload?",
    "Summarise the support history of customer C101.",
    "Are multiple customers reporting similar issues?",
    "What should the support team investigate first?",
]


# ------------------------------------------------------------ formatting
def _line(t):
    return (f"{t.request_code} ({t.customer.customer_id}) {t.subject} - "
            f"{t.get_priority_display()} priority, {t.get_status_display()}, "
            f"{sla_info(t)['label']}")


def _listing(title, qs, empty):
    """(text, tickets) for a queryset: exact total, first MAX_LISTED rows."""
    total = qs.count()
    if total == 0:
        return empty, []
    shown = list(qs[:MAX_LISTED])
    lines = [f"{title}: {total}"] + [f"- {_line(t)}" for t in shown]
    if total > len(shown):
        lines.append(f"...and {total - len(shown)} more (see the Requests page).")
    return "\n".join(lines), shown


def _result(intent, answer, tickets=(), method="database", **extra):
    return {"intent": intent, "answer": answer, "tickets": list(tickets),
            "method": method, "ai": {"requested": False, "used": False, "note": ""},
            **extra}


def _evidence(t):
    return {"ticket_id": t.pk, "request_code": t.request_code, "customer_id": t.customer.customer_id,
            "subject": t.subject, "status": t.status, "priority": t.priority,
            "sla": sla_info(t)["label"], "assigned_to": t.assigned_to.display_name if t.assigned_to else None,
            "created_at": t.created_at, "updated_at": t.updated_at}


def _kb(query):
    return [{"id": a.pk, "title": a.title, "category": a.category,
             "excerpt": a.content[:200], "score": round(s, 2)}
            for a, s in search_knowledge(query)]


# --------------------------------------------------------------- handlers
def urgent(user, q):
    now = timezone.now()
    qs = visible_tickets(user).filter(
        open_q() & (Q(priority="critical") | breached_q(now) | at_risk_q(now))
    ).order_by("sla_deadline", "created_at")
    text, tickets = _listing("Requests needing immediate attention (critical, SLA breached or due soon)",
                             qs, "No open requests are critical, breached or about to breach their SLA.")
    return _result("urgent", text, tickets)


def critical(user, q):
    qs = visible_tickets(user).filter(open_q() & Q(priority="critical")).order_by("sla_deadline")
    text, tickets = _listing("Open critical requests", qs, "There are no open critical requests.")
    return _result("critical", text, tickets)


def breached(user, q):
    qs = visible_tickets(user).filter(breached_q()).order_by("sla_deadline")
    text, tickets = _listing("Requests that have breached their SLA", qs,
                             "No open requests have breached their SLA.")
    return _result("sla_breached", text, tickets)


def at_risk(user, q):
    qs = visible_tickets(user).filter(at_risk_q()).order_by("sla_deadline")
    text, tickets = _listing("Requests approaching their SLA deadline", qs,
                             "No open requests are approaching their SLA deadline.")
    return _result("sla_at_risk", text, tickets)


def unresolved(user, q):
    qs = visible_tickets(user).filter(open_q()).order_by("sla_deadline", "created_at")
    text, tickets = _listing("Unresolved requests", qs, "There are no unresolved requests.")
    return _result("unresolved", text, tickets)


def long_waiting(user, q):
    match = re.search(r"(\d+|one|two|three|four|five|seven)\s*days?", q)
    days = 2
    if match:
        days = NUMBER_WORDS.get(match.group(1)) or int(match.group(1))
    cutoff = timezone.now() - timedelta(days=days)
    qs = visible_tickets(user).filter(open_q() & Q(created_at__lt=cutoff)).order_by("created_at")
    text, tickets = _listing(f"Unresolved requests waiting more than {days} day(s)", qs,
                             f"No unresolved requests have been waiting more than {days} day(s).")
    return _result("long_waiting", text, tickets)


def category_open(user, q, category):
    label = Ticket.Category(category).label
    qs = visible_tickets(user).filter(open_q() & Q(category=category)).order_by("sla_deadline")
    text, tickets = _listing(f"Open {label.lower()} requests", qs,
                             f"There are no open {label.lower()} requests.")
    return _result("category_open", text, tickets, knowledge=_kb(f"{label} {q}"))


def workload(user, q):
    rows = [r for r in stats.workload(user)]
    if not rows:
        return _result("workload", "There is no workload data available to you.")
    top = rows[0]    # workload() is sorted by pending, highest first
    if top["pending"] == 0:
        return _result("workload", "No agent currently has pending requests.", workload=rows)
    lines = [f"{top['name']} has the highest pending workload: {top['pending']} pending "
             f"({top['overdue']} overdue, {top['critical']} critical)."]
    lines += [f"- {r['name']}: {r['pending']} pending, {r['overdue']} overdue, "
              f"{r['critical']} critical, {r['resolved']} resolved" for r in rows]
    qs = visible_tickets(user).filter(open_q() & Q(assigned_to_id=top["agent_id"])).order_by("sla_deadline")
    return _result("workload", "\n".join(lines), qs[:MAX_LISTED], workload=rows)


def recurring(user, q):
    groups = find_recurring_issues(visible_tickets(user))
    if not groups:
        return _result("recurring", "No groups of similar unresolved requests were found among "
                       "the records you can view.", method="database+tfidf")
    lines, tickets = ["Potentially related complaints (similar wording across customers):"], []
    for g in groups[:3]:
        codes = ", ".join(t.request_code for t in g["tickets"])
        lines.append(f"- {g['count']} unresolved {g['category_label'].lower()} requests from "
                     f"{g['customer_count']} customers: {codes}")
        tickets += g["tickets"]
    lines.append("This is based on similar wording only. It does not prove a common root cause - "
                 "a manager should review these requests together.")
    return _result("recurring", "\n".join(lines), tickets[:MAX_LISTED * 2],
                   method="database+tfidf",
                   knowledge=_kb(" ".join(t.subject for t in groups[0]["tickets"])))


def duplicates(user, q):
    pairs = find_duplicates(visible_tickets(user))
    if not pairs:
        return _result("duplicates", "No potential duplicate requests were found.",
                       method="database+tfidf")
    lines, tickets = ["Potential duplicate requests (same customer, very similar text):"], []
    for p in pairs[:5]:
        a, b = p["tickets"]
        lines.append(f"- {a.request_code} and {b.request_code} ({a.customer.customer_id}), "
                     f"similarity {p['similarity']}")
        tickets += [a, b]
    lines.append("Please review them; nothing is merged automatically.")
    return _result("duplicates", "\n".join(lines), tickets, method="database+tfidf")


def investigate_first(user, q):
    now = timezone.now()
    lines, tickets = ["Suggested starting points (rule-based, from current data):"], []
    groups = find_recurring_issues(visible_tickets(user))
    if groups:
        g = groups[0]
        lines.append(f"1. Review the group of {g['count']} similar {g['category_label'].lower()} "
                     f"requests from {g['customer_count']} customers: "
                     + ", ".join(t.request_code for t in g["tickets"]) + ".")
        tickets += g["tickets"]
    top = visible_tickets(user).filter(
        open_q() & Q(priority__in=["critical", "high"]) & breached_q(now)
    ).order_by("sla_deadline")[:3]
    if top:
        lines.append(f"{2 if groups else 1}. Most overdue critical/high requests: "
                     + ", ".join(t.request_code for t in top) + ".")
        tickets += list(top)
    if not groups and not top:
        return _result("investigate_first", "Nothing stands out: no similar-issue groups and no "
                       "breached critical or high requests.")
    return _result("investigate_first", "\n".join(lines), tickets, method="database+tfidf")


def knowledge(user, q):
    articles = _kb(q)
    if not articles:
        return _result("knowledge", "I could not find a knowledge-base article for that.")
    lines = ["Relevant knowledge-base articles:"] + [f"- {a['title']}" for a in articles]
    return _result("knowledge", "\n".join(lines), knowledge=articles, method="knowledge-base")


# ---------------------------------------------------- customer questions
def _customer_not_found(code):
    # Same message whether the customer does not exist or is out of scope, so
    # it never reveals that a customer exists.
    return _result("customer", f"I found no customer {code.upper()} among the records you are "
                   "authorised to view.")


def customer_unresolved(user, code):
    customer = visible_customers(user).filter(customer_id__iexact=code).first()
    if not customer:
        return _customer_not_found(code)
    qs = visible_tickets(user).filter(customer=customer).filter(open_q()).order_by("sla_deadline")
    text, tickets = _listing(f"Unresolved requests for {customer.customer_id}", qs,
                             f"{customer.customer_id} has no unresolved requests that you can view.")
    return _result("customer_unresolved", text, tickets)


def _deterministic_summary(customer, tickets):
    open_t = [t for t in tickets if t.is_open]
    done = [t for t in tickets if not t.is_open]
    cats = {}
    for t in tickets:
        cats[t.get_category_display()] = cats.get(t.get_category_display(), 0) + 1
    lines = [f"{customer.customer_id}: {len(tickets)} request(s) you can view - "
             f"{len(open_t)} unresolved, {len(done)} resolved/closed."]
    lines.append("Categories: " + ", ".join(f"{k} ({v})" for k, v in sorted(cats.items())) + ".")
    reopened = [t for t in tickets if t.reopen_count]
    if reopened:
        lines.append("Reopened: " + ", ".join(f"{t.request_code} ({t.reopen_count}x)" for t in reopened) + ".")
    if open_t:
        lines.append("Unresolved:")
        lines += [f"- {_line(t)}" for t in open_t[:MAX_LISTED]]
    if done:
        lines.append("Previous resolutions:")
        lines += [f"- {t.request_code}: {t.resolution[:140]}" for t in done[:5] if t.resolution]
    return "\n".join(lines)


def customer_summary(user, code):
    customer = visible_customers(user).filter(customer_id__iexact=code).first()
    if not customer:
        return _customer_not_found(code)
    tickets = list(visible_tickets(user).filter(customer=customer).order_by("-created_at")[:50])
    if not tickets:
        return _result("customer_summary", f"{customer.customer_id} has no requests that you can view.")
    result = _result("customer_summary", _deterministic_summary(customer, tickets), tickets[:MAX_LISTED],
                     customer_id=customer.customer_id)

    # ---- Optional Claude summary: every gate must pass, otherwise fall back ----
    ai = result["ai"]
    ai["requested"] = True
    if not llm.is_configured():
        ai["note"] = "External AI is disabled. This summary was generated from the database."
    elif not external_ai_allowed(customer):
        ai["note"] = ("This customer is restricted from external AI processing, so no data was "
                      "sent. This summary was generated from the database.")
    else:
        # Minimum necessary data, already permission-scoped, PII masked, customer
        # referred to by ID only (no name, email or phone).
        context = "\n".join(
            f"{t.request_code} | {t.category} | {t.status} | {t.priority} | created {t.created_at:%Y-%m-%d} | "
            f"{mask_pii(t.subject)} | {mask_pii(t.description)[:400]} | resolution: {mask_pii(t.resolution)[:200]}"
            for t in tickets[:20])
        try:
            summary = llm.complete(
                "You summarise customer support history for a support employee. Use ONLY the "
                "records provided. Mention request IDs. If something is not in the records, "
                "say it is unknown. Do not invent details.",
                f"Customer {customer.customer_id}. Records:\n{context}\n\nSummarise the main problems, "
                "unresolved requests, previous resolutions and pending actions.")
            result["answer"] = summary + "\n\n(Database facts below)\n" + result["answer"]
            result["method"] = "database+claude"
            ai["used"] = True
            ai["note"] = "Summary written by an external AI from masked records; verify against the requests listed."
        except llm.LLMUnavailable as exc:
            ai["note"] = f"{exc} Showing the database-generated summary instead."
    return result


# ------------------------------------------------------------------ router
def detect_and_run(user, question):
    q = question.lower()
    code_match = CUSTOMER_RE.search(question)

    if code_match:
        code = code_match.group(0)
        if any(w in q for w in ("summar", "history", "overview")):
            return customer_summary(user, code)
        return customer_unresolved(user, code)
    if "duplicate" in q:
        return duplicates(user, q)
    if any(w in q for w in ("investigate first", "look at first", "start with")):
        return investigate_first(user, q)
    if any(w in q for w in ("similar", "recurring", "multiple customers", "same issue", "common")):
        return recurring(user, q)
    if any(w in q for w in ("workload", "busiest", "overloaded", "most tickets", "most requests")):
        return workload(user, q)
    if ("sla" in q or "deadline" in q) and any(w in q for w in ("risk", "approaching", "about to", "near", "close to")):
        return at_risk(user, q)
    if "sla" in q and any(w in q for w in ("breach", "exceed", "overdue", "missed")):
        return breached(user, q)
    if "overdue" in q:
        return breached(user, q)
    if "critical" in q:
        return critical(user, q)
    if "waiting" in q and ("day" in q or "longer" in q):
        return long_waiting(user, q)
    if any(w in q for w in ("immediate", "urgent", "attention")):
        return urgent(user, q)
    # "How do I...?" questions are about procedures, so they go to the knowledge
    # base even when they mention a category word like "payment".
    if any(w in q for w in ("how do", "how to", "how can", "troubleshoot", "steps", "article", "knowledge")):
        return knowledge(user, q)
    for word, category in CATEGORY_WORDS.items():
        if word in q:
            return category_open(user, q, category)
    if any(w in q for w in ("unresolved", "open", "pending")):
        return unresolved(user, q)

    # Unknown question: retrieval only. Never guess.
    matches = similar_tickets(user, question)
    articles = _kb(question)
    if not matches and not articles:
        return _result("unknown", "I can't answer that from the data I have access to. "
                       "Try one of the supported questions.", suggestions=SUPPORTED)
    lines = ["I could not match that to a specific question type. These are the closest "
             "records I found (text similarity only):"]
    lines += [f"- {_line(t)} (match {s:.2f})" for t, s in matches]
    lines += [f"- Knowledge base: {a['title']}" for a in articles]
    return _result("search", "\n".join(lines), [t for t, _ in matches],
                   method="database+tfidf", knowledge=articles, suggestions=SUPPORTED)


def ask(user, question):
    result = detect_and_run(user, question)
    tickets = result.pop("tickets")
    result["evidence"] = [_evidence(t) for t in tickets]
    result["request_codes"] = [t.request_code for t in tickets]
    result.setdefault("knowledge", [])
    result["freshness"] = {
        "generated_at": timezone.now(),
        "note": "Counts and lists come from live database queries. Similarity results are "
                "computed at request time (no stored index), so they reflect current data.",
    }
    log_action(user, AuditLog.Action.AI_QUERY, "assistant", user.pk, {
        "question": mask_pii(question)[:300],
        "intent": result["intent"],
        "request_codes": result["request_codes"][:30],
        "external_ai_used": result["ai"]["used"],
        "external_ai_note": result["ai"]["note"],
    })
    return result
