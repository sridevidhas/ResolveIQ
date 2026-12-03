"""Tests for the endpoints added for the frontend: insights, reports, briefing,
activity feed, global search and the customer list counts."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from assistant.models import KnowledgeArticle
from audit.models import AuditLog
from audit.services import log_action
from tickets.models import Ticket
from tickets.testing import client_for, make_customer, make_ticket, make_user, results


class Base(TestCase):
    def setUp(self):
        self.manager = make_user("mgr", "manager")
        self.a = make_user("agent_a", "agent")
        self.b = make_user("agent_b", "agent")
        self.c1, self.c2 = make_customer("C101", name="Maya Fernandez"), make_customer("C102", name="Liam OConnor")


class InsightsTests(Base):
    def test_insights_for_unassigned_breached_ticket_recommend_assign_and_escalate(self):
        t = make_ticket(self.c1, None, severity="critical", impact="high", due_h=-4, category="payment")
        data = client_for(self.manager).get(f"/api/tickets/{t.pk}/insights/").data
        codes = [a["code"] for a in data["next_actions"]]
        self.assertIn("escalate", codes)
        self.assertIn("assign", codes)
        t.refresh_from_db()
        self.assertIsNone(t.assigned_to)       # suggestions never change anything

    def test_follow_up_and_resolved_actions(self):
        waiting = make_ticket(self.c1, self.a, status="waiting_customer")
        done = make_ticket(self.c1, self.a, status="resolved", resolution="ok")
        api = client_for(self.manager)
        self.assertIn("follow_up", [a["code"] for a in api.get(f"/api/tickets/{waiting.pk}/insights/").data["next_actions"]])
        self.assertEqual([a["code"] for a in api.get(f"/api/tickets/{done.pk}/insights/").data["next_actions"]], ["close"])

    def test_duplicates_and_related_are_found_and_scoped(self):
        text = ("Invoice shows wrong company address", "Our invoice shows an old company address, please correct it.")
        mine = make_ticket(self.c1, self.a, category="billing", subject=text[0], description=text[1])
        dup = make_ticket(self.c1, self.a, category="billing", subject="Invoice has wrong company address",
                          description="The invoice still shows the old company address.")
        hidden = make_ticket(self.c2, self.b, category="billing", subject=text[0], description=text[1])
        for api, expect_hidden in ((client_for(self.a), False), (client_for(self.manager), True)):
            data = api.get(f"/api/tickets/{mine.pk}/insights/").data
            self.assertEqual([d["ticket"]["request_code"] for d in data["duplicates"]], [dup.request_code])
            seen = {r["ticket"]["request_code"] for r in data["related"]}
            self.assertEqual(hidden.request_code in seen, expect_hidden)

    def test_agent_cannot_get_insights_for_another_agents_ticket(self):
        t = make_ticket(self.c2, self.b)
        self.assertEqual(client_for(self.a).get(f"/api/tickets/{t.pk}/insights/").status_code, 404)


class ReportsAndBriefingTests(Base):
    def test_reports_use_real_numbers(self):
        now = timezone.now()
        fast = make_ticket(self.c1, self.a, status="resolved", resolution="x", age_h=10, due_h=5)
        slow = make_ticket(self.c1, self.a, status="resolved", resolution="x", age_h=30, due_h=-10)
        Ticket.objects.filter(pk=fast.pk).update(resolved_at=now - timedelta(hours=6))   # took 4h, within SLA
        Ticket.objects.filter(pk=slow.pk).update(resolved_at=now - timedelta(hours=2))   # took 28h, after SLA
        make_ticket(self.c1, self.a, due_h=-3)
        r = client_for(self.manager).get("/api/reports/?days=7").data
        self.assertEqual(r["avg_resolution_hours"], 16.0)
        self.assertEqual(r["sla_compliance"]["finished_with_sla"], 2)
        self.assertEqual(r["sla_compliance"]["met"], 1)
        self.assertEqual(r["sla_compliance"]["percent"], 50.0)
        self.assertEqual(r["sla_compliance"]["open_breached_now"], 1)
        self.assertEqual(sum(d["created"] for d in r["series"]), 3)
        self.assertEqual(sum(d["resolved"] for d in r["series"]), 2)
        self.assertEqual(len(r["series"]), 8)
        self.assertIsNone(r["recurring_trend"])

    def test_reports_empty_data_is_null_not_fabricated(self):
        r = client_for(self.manager).get("/api/reports/").data
        self.assertIsNone(r["avg_resolution_hours"])
        self.assertIsNone(r["sla_compliance"]["percent"])

    def test_reports_are_scoped_to_the_agent(self):
        make_ticket(self.c1, self.a)
        make_ticket(self.c2, self.b)
        r = client_for(self.a).get("/api/reports/").data
        self.assertEqual(sum(d["created"] for d in r["series"]), 1)
        self.assertEqual([w["name"] for w in r["workload"]], ["agent_a"])

    def test_briefing_is_rule_based_and_scoped(self):
        mine = make_ticket(self.c1, self.a, severity="critical", impact="high", due_h=-4, category="payment")
        other = make_ticket(self.c2, self.b, severity="critical", impact="high", due_h=-4, category="payment")
        for user, expected in ((self.manager, {mine.request_code, other.request_code}), (self.a, {mine.request_code})):
            data = client_for(user).get("/api/briefing/").data
            self.assertFalse(data["ai_generated"])
            codes = {c for item in data["items"] for c in item["request_codes"]}
            self.assertEqual(codes, expected)
            self.assertTrue(any(i["kind"] == "urgent" for i in data["items"]))

    def test_briefing_is_empty_when_nothing_needs_attention(self):
        make_ticket(self.c1, self.a, due_h=40, severity="low")
        self.assertEqual(client_for(self.manager).get("/api/briefing/").data["items"], [])


class ActivityAndSearchTests(Base):
    def setUp(self):
        super().setUp()
        self.ta = make_ticket(self.c1, self.a, subject="A's ticket")
        self.tb = make_ticket(self.c2, self.b, subject="B's ticket")
        log_action(self.a, AuditLog.Action.NOTE_ADDED, "ticket", self.ta.pk, {"text": "mine"})
        log_action(self.b, AuditLog.Action.NOTE_ADDED, "ticket", self.tb.pk, {"text": "theirs"})
        log_action(self.b, AuditLog.Action.AI_QUERY, "assistant", self.b.pk, {"question": "secret"})

    def test_activity_feed_is_scoped(self):
        agent_rows = results(client_for(self.a).get("/api/activity/"))
        self.assertTrue(agent_rows)
        self.assertTrue(all(r["ticket_code"] in (None, self.ta.request_code) for r in agent_rows))
        self.assertFalse(any(r["details"].get("text") == "theirs" for r in agent_rows))
        self.assertFalse(any(r["details"].get("question") == "secret" for r in agent_rows))
        manager_rows = results(client_for(self.manager).get("/api/activity/"))
        self.assertTrue(any(r["details"].get("text") == "theirs" for r in manager_rows))

    def test_activity_filters(self):
        api = client_for(self.manager)
        notes = results(api.get("/api/activity/?action=note_added"))
        self.assertEqual({r["action"] for r in notes}, {"note_added"})
        found = results(api.get(f"/api/activity/?search={self.tb.request_code}"))
        self.assertTrue(found)
        self.assertTrue(all(r["ticket_code"] == self.tb.request_code for r in found))
        self.assertEqual(client_for(self.manager).get("/api/activity/").data["count"],
                         AuditLog.objects.count())

    def test_activity_requires_login(self):
        from rest_framework.test import APIClient
        self.assertEqual(APIClient().get("/api/activity/").status_code, 401)

    def test_global_search_only_returns_authorised_records(self):
        KnowledgeArticle.objects.create(title="Fixing ticket loops", content="x")
        agent = client_for(self.a).get("/api/search/?q=ticket").data
        self.assertEqual([t["request_code"] for t in agent["tickets"]], [self.ta.request_code])
        self.assertEqual(len(agent["articles"]), 1)
        self.assertEqual(client_for(self.a).get("/api/search/?q=C102").data["customers"], [])
        self.assertEqual(client_for(self.a).get("/api/search/?q=Liam").data["customers"], [])
        manager = client_for(self.manager).get("/api/search/?q=ticket").data
        self.assertEqual(len(manager["tickets"]), 2)
        self.assertEqual(client_for(self.manager).get("/api/search/?q=C102").data["customers"][0]["customer_id"], "C102")

    def test_search_needs_two_characters(self):
        self.assertEqual(client_for(self.manager).get("/api/search/?q=a").data,
                         {"tickets": [], "customers": [], "articles": []})


class CustomerListCountTests(Base):
    def test_open_ticket_count_is_per_visible_tickets(self):
        make_ticket(self.c1, self.a)
        make_ticket(self.c1, self.a, status="resolved", resolution="x")
        make_ticket(self.c1, self.b)                           # another agent's open ticket for C101
        count = lambda user: {c["customer_id"]: c["open_tickets"]
                              for c in results(client_for(user).get("/api/customers/"))}
        self.assertEqual(count(self.manager), {"C101": 2, "C102": 0})
        self.assertEqual(count(self.a), {"C101": 1})           # only the ticket they can see
