import csv
import tempfile
from datetime import timedelta
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from audit.models import AuditLog
from customers.models import Customer
from tickets.models import SLAPolicy, Ticket
from tickets.services.duplicates import find_duplicates
from tickets.services.priority import compute_priority
from tickets.services.similarity import find_recurring_issues
from tickets.services.sla import (breached_q, deadline_for, get_sla_hours, long_waiting_q,
                                  sla_info)
from tickets.testing import client_for, make_customer, make_ticket, make_user, results

NOW = timezone.now()


def unsaved(**kw):
    base = dict(severity="medium", business_impact="low", affected_customers=1,
                category="general", status="open", created_at=NOW,
                sla_deadline=NOW + timedelta(hours=24))
    base.update(kw)
    return Ticket(**base)


# ------------------------------------------------------------------ priority
class PriorityEngineTests(SimpleTestCase):
    def test_fresh_low_severity_is_low(self):
        level, score, reasons = compute_priority(unsaved(severity="low"), NOW)
        self.assertEqual(level, "low")
        self.assertEqual(len(reasons), 1)

    def test_critical_payment_with_high_impact_is_critical_with_reasons(self):
        level, score, reasons = compute_priority(
            unsaved(severity="critical", category="payment", business_impact="high"), NOW)
        self.assertEqual(level, "critical")
        self.assertEqual(score, 70)
        joined = " ".join(reasons)
        self.assertIn("Severity is critical", joined)
        self.assertIn("Payment issue", joined)
        self.assertIn("High business impact", joined)

    def test_many_affected_customers_raise_priority(self):
        few, _, _ = compute_priority(unsaved(severity="high"), NOW)
        many, score, reasons = compute_priority(unsaved(severity="high", affected_customers=8), NOW)
        self.assertEqual(few, "medium")
        self.assertEqual(many, "high")
        self.assertTrue(any("customers affected" in r for r in reasons))

    def test_breached_sla_and_waiting_time_escalate(self):
        t = unsaved(created_at=NOW - timedelta(hours=30), sla_deadline=NOW - timedelta(hours=6))
        level, score, reasons = compute_priority(t, NOW)
        self.assertEqual(level, "high")
        self.assertTrue(any("SLA deadline exceeded" in r for r in reasons))
        self.assertTrue(any("Unresolved for 30h" in r for r in reasons))

    def test_finished_ticket_ignores_time_and_sla_factors(self):
        t = unsaved(created_at=NOW - timedelta(hours=30), sla_deadline=NOW - timedelta(hours=6),
                    status="resolved")
        _, score, reasons = compute_priority(t, NOW)
        self.assertEqual(score, 15)
        self.assertFalse(any("SLA" in r for r in reasons))


# ----------------------------------------------------------------------- SLA
class SLATests(TestCase):
    def test_sla_states(self):
        self.assertEqual(sla_info(unsaved(sla_deadline=NOW - timedelta(hours=3)), NOW)["state"], "breached")
        self.assertEqual(sla_info(unsaved(sla_deadline=NOW + timedelta(hours=2)), NOW)["state"], "at_risk")
        self.assertEqual(sla_info(unsaved(sla_deadline=NOW + timedelta(hours=30)), NOW)["state"], "on_track")
        self.assertEqual(sla_info(unsaved(status="closed"), NOW)["state"], "met")

    def test_overdue_label_and_remaining_seconds(self):
        info = sla_info(unsaved(sla_deadline=NOW - timedelta(hours=3)), NOW)
        self.assertEqual(info["label"], "Overdue by 3h 0m")
        self.assertEqual(info["seconds_remaining"], -3 * 3600)

    def test_defaults_and_admin_configurable_policy(self):
        self.assertEqual(get_sla_hours(), {"critical": 2, "high": 8, "medium": 24, "low": 48})
        SLAPolicy.objects.create(priority="critical", hours=1)
        self.assertEqual(get_sla_hours()["critical"], 1)
        self.assertEqual(get_sla_hours()["low"], 48)
        self.assertEqual(deadline_for("critical", NOW), NOW + timedelta(hours=1))

    def test_orm_filters_match_python_rules(self):
        c = make_customer("C1")
        late = make_ticket(c, due_h=-5)
        ok = make_ticket(c, due_h=30)
        done_late = make_ticket(c, due_h=-5, status="resolved", resolution="x")
        old = make_ticket(c, age_h=60, due_h=30)
        self.assertEqual(set(Ticket.objects.filter(breached_q())), {late})
        self.assertEqual(set(Ticket.objects.filter(long_waiting_q())), {old})
        self.assertNotIn(done_late, Ticket.objects.filter(breached_q()))
        self.assertNotIn(ok, Ticket.objects.filter(breached_q()))

    def test_recalculate_priorities_command(self):
        c = make_customer("C1")
        t = make_ticket(c, age_h=30, due_h=-6)          # computed: high
        Ticket.objects.filter(pk=t.pk).update(priority="low", priority_score=0)
        overridden = make_ticket(c, age_h=30, due_h=-6)
        Ticket.objects.filter(pk=overridden.pk).update(
            priority="low", priority_overridden=True, priority_score=0)
        call_command("recalculate_priorities", stdout=StringIO())
        t.refresh_from_db()
        overridden.refresh_from_db()
        self.assertEqual(t.priority, "high")
        self.assertEqual(overridden.priority, "low")     # manual override is respected
        log = AuditLog.objects.get(entity_id=str(t.pk), action="priority_changed")
        self.assertIsNone(log.actor)
        self.assertTrue(log.details["auto"])


# ----------------------------------------------------------------- lifecycle
class LifecycleTests(TestCase):
    def setUp(self):
        self.manager = make_user("mgr", "manager")
        self.agent = make_user("agent", "agent")
        self.customer = make_customer("C1")
        self.api = client_for(self.manager)

    def create(self, **kw):
        data = {"customer": "C1", "subject": "Payment failed", "description": "Card declined",
                "category": "payment", "severity": "high"}
        data.update(kw)
        return self.api.post("/api/tickets/", data, format="json")

    def test_create_generates_code_deadline_priority_and_audit(self):
        r = self.create(business_impact="high", affected_customers=6)
        self.assertEqual(r.status_code, 201)
        self.assertRegex(r.data["request_code"], r"^REQ-\d+$")
        self.assertEqual(r.data["status"], "new")
        self.assertIsNotNone(r.data["sla_deadline"])
        self.assertTrue(r.data["priority_reasons"])
        log = AuditLog.objects.get(entity_id=str(r.data["id"]), action="created")
        self.assertEqual(log.actor, self.manager)

    def test_create_validation_errors(self):
        r = self.api.post("/api/tickets/", {"customer": "C1"}, format="json")
        self.assertEqual(r.status_code, 400)
        for field in ("subject", "description", "category", "severity"):
            self.assertIn(field, r.data)
        self.assertEqual(self.create(customer="NOPE").status_code, 400)
        self.assertEqual(self.create(category="bogus").status_code, 400)
        self.assertEqual(self.create(affected_customers=0).status_code, 400)

    def test_agent_created_ticket_is_assigned_to_agent(self):
        make_ticket(self.customer, self.agent)       # makes C1 visible to the agent
        r = client_for(self.agent).post("/api/tickets/", {
            "customer": "C1", "subject": "s", "description": "d", "category": "general",
            "severity": "low"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["assigned_to"], self.agent.pk)

    def test_resolve_requires_resolution_then_sets_resolved_at(self):
        t = make_ticket(self.customer, self.agent)
        url = f"/api/tickets/{t.pk}/set_status/"
        self.assertEqual(self.api.post(url, {"status": "resolved"}, format="json").status_code, 400)
        r = self.api.post(url, {"status": "resolved", "resolution": "Restarted the service"}, format="json")
        self.assertEqual(r.status_code, 200)
        t.refresh_from_db()
        self.assertEqual(t.status, "resolved")
        self.assertIsNotNone(t.resolved_at)
        self.assertEqual(t.resolution, "Restarted the service")
        log = AuditLog.objects.get(entity_id=str(t.pk), action="status_changed")
        self.assertEqual(log.details["to"], "resolved")

    def test_invalid_status_transitions_rejected(self):
        t = make_ticket(self.customer, self.agent, status="closed", resolution="done")
        url = f"/api/tickets/{t.pk}/set_status/"
        self.assertEqual(self.api.post(url, {"status": "open"}, format="json").status_code, 400)
        same = make_ticket(self.customer, self.agent, status="open")
        self.assertEqual(self.api.post(f"/api/tickets/{same.pk}/set_status/",
                                       {"status": "open"}, format="json").status_code, 400)
        self.assertEqual(self.api.post(url, {"status": "nonsense"}, format="json").status_code, 400)

    def test_reopen_needs_reason_and_resets_sla_clock(self):
        t = make_ticket(self.customer, self.agent, status="resolved", resolution="done", due_h=-50)
        url = f"/api/tickets/{t.pk}/reopen/"
        self.assertEqual(self.api.post(url, {"reason": ""}, format="json").status_code, 400)
        self.assertEqual(self.api.post(url, {"reason": "Problem returned"}, format="json").status_code, 200)
        t.refresh_from_db()
        self.assertEqual(t.status, "open")
        self.assertEqual(t.reopen_count, 1)
        self.assertIsNone(t.resolved_at)
        self.assertGreater(t.sla_deadline, timezone.now())
        self.assertTrue(AuditLog.objects.filter(entity_id=str(t.pk), action="reopened").exists())

    def test_cannot_reopen_open_ticket(self):
        t = make_ticket(self.customer, self.agent)
        r = self.api.post(f"/api/tickets/{t.pk}/reopen/", {"reason": "x"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_priority_override_needs_reason_and_is_audited(self):
        t = make_ticket(self.customer, self.agent, severity="low")
        url = f"/api/tickets/{t.pk}/override_priority/"
        self.assertEqual(self.api.post(url, {"priority": "critical", "reason": " "}, format="json").status_code, 400)
        self.assertEqual(self.api.post(url, {"priority": "urgent!", "reason": "x"}, format="json").status_code, 400)
        r = self.api.post(url, {"priority": "critical", "reason": "Executive escalation"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["priority"], "critical")
        self.assertTrue(r.data["priority_overridden"])
        log = AuditLog.objects.get(entity_id=str(t.pk), action="priority_overridden")
        self.assertEqual(log.details["reason"], "Executive escalation")
        self.assertEqual(log.details["from"], "low")

    def test_assign_only_to_active_agents(self):
        t = make_ticket(self.customer)
        other_manager = make_user("mgr2", "manager")
        url = f"/api/tickets/{t.pk}/assign/"
        self.assertEqual(self.api.post(url, {"assignee": other_manager.pk}, format="json").status_code, 400)
        r = self.api.post(url, {"assignee": self.agent.pk}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["assigned_to"], self.agent.pk)
        self.assertEqual(self.api.post(url, {"assignee": self.agent.pk}, format="json").status_code, 400)
        self.assertTrue(AuditLog.objects.filter(entity_id=str(t.pk), action="assigned").exists())

    def test_internal_note_is_stored_in_history(self):
        t = make_ticket(self.customer, self.agent)
        url = f"/api/tickets/{t.pk}/notes/"
        self.assertEqual(client_for(self.agent).post(url, {"text": "  "}, format="json").status_code, 400)
        self.assertEqual(client_for(self.agent).post(url, {"text": "Called the customer"}, format="json").status_code, 201)
        history = client_for(self.agent).get(f"/api/tickets/{t.pk}/history/").data
        note = [h for h in history if h["action"] == "note_added"][0]
        self.assertEqual(note["details"]["text"], "Called the customer")
        self.assertEqual(note["actor_name"], "agent")

    def test_patch_details_recalculates_priority_and_logs(self):
        t = make_ticket(self.customer, self.agent, severity="low")
        r = self.api.patch(f"/api/tickets/{t.pk}/", {"severity": "critical", "business_impact": "high"},
                           format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["priority"], "high")
        self.assertTrue(AuditLog.objects.filter(entity_id=str(t.pk), action="updated").exists())
        self.assertTrue(AuditLog.objects.filter(entity_id=str(t.pk), action="priority_changed").exists())


# --------------------------------------------------------------- permissions
class AccessControlTests(TestCase):
    def setUp(self):
        self.admin = make_user("admin", "admin")
        self.manager = make_user("mgr", "manager")
        self.a = make_user("agent_a", "agent")
        self.b = make_user("agent_b", "agent")
        self.c1, self.c2, self.c3 = make_customer("C1"), make_customer("C2"), make_customer("C3")
        self.ta = make_ticket(self.c1, self.a, subject="A's ticket")
        self.tb = make_ticket(self.c2, self.b, subject="B's ticket")
        self.unassigned = make_ticket(self.c3, None, subject="Nobody's ticket")

    def codes(self, user):
        return {t["request_code"] for t in results(client_for(user).get("/api/tickets/"))}

    def test_ticket_list_is_scoped_by_role(self):
        self.assertEqual(self.codes(self.admin), {self.ta.request_code, self.tb.request_code, self.unassigned.request_code})
        self.assertEqual(self.codes(self.manager), self.codes(self.admin))
        self.assertEqual(self.codes(self.a), {self.ta.request_code})
        self.assertEqual(self.codes(self.b), {self.tb.request_code})

    def test_agent_cannot_reach_another_agents_ticket_by_any_route(self):
        api = client_for(self.a)
        base = f"/api/tickets/{self.tb.pk}/"
        self.assertEqual(api.get(base).status_code, 404)
        self.assertEqual(api.get(base + "history/").status_code, 404)
        self.assertEqual(api.patch(base, {"subject": "hacked"}, format="json").status_code, 404)
        self.assertEqual(api.post(base + "set_status/", {"status": "resolved", "resolution": "x"}, format="json").status_code, 404)
        self.assertEqual(api.post(base + "notes/", {"text": "x"}, format="json").status_code, 404)
        self.assertEqual(api.post(base + "reopen/", {"reason": "x"}, format="json").status_code, 404)
        self.tb.refresh_from_db()
        self.assertEqual(self.tb.subject, "B's ticket")
        self.assertEqual(api.get(f"/api/tickets/{self.unassigned.pk}/").status_code, 404)

    def test_agent_cannot_use_manager_actions_even_on_own_ticket(self):
        api = client_for(self.a)
        base = f"/api/tickets/{self.ta.pk}/"
        self.assertEqual(api.post(base + "assign/", {"assignee": self.b.pk}, format="json").status_code, 403)
        self.assertEqual(api.post(base + "override_priority/", {"priority": "low", "reason": "x"}, format="json").status_code, 403)
        self.assertEqual(api.get(base + "recommend_agent/").status_code, 403)
        self.assertEqual(api.get("/api/escalations/").status_code, 403)

    def test_customer_visibility_is_derived_from_visible_tickets(self):
        ids = lambda u: {c["customer_id"] for c in results(client_for(u).get("/api/customers/"))}
        self.assertEqual(ids(self.a), {"C1"})
        self.assertEqual(ids(self.b), {"C2"})
        self.assertEqual(ids(self.manager), {"C1", "C2", "C3"})

    def test_agent_cannot_open_other_customers_detail_or_360(self):
        api = client_for(self.a)
        self.assertEqual(api.get(f"/api/customers/{self.c1.pk}/").status_code, 200)
        self.assertEqual(api.get(f"/api/customers/{self.c2.pk}/").status_code, 404)
        self.assertEqual(api.get(f"/api/customers/{self.c2.pk}/360/").status_code, 404)
        self.assertEqual(api.get(f"/api/customers/{self.c3.pk}/360/").status_code, 404)
        self.assertEqual(api.get("/api/customers/?search=C2").data["count"], 0)

    def test_customer_360_only_counts_the_users_visible_tickets(self):
        # Another agent also has a ticket for C1; agent A must not see it.
        make_ticket(self.c1, self.b, subject="B's ticket for C1")
        r360 = client_for(self.a).get(f"/api/customers/{self.c1.pk}/360/").data
        self.assertEqual(r360["counts"]["total"], 1)
        self.assertEqual([t["subject"] for t in r360["unresolved"]], ["A's ticket"])
        manager = client_for(self.manager).get(f"/api/customers/{self.c1.pk}/360/").data
        self.assertEqual(manager["counts"]["total"], 2)

    def test_agent_cannot_create_ticket_for_out_of_scope_customer(self):
        api = client_for(self.a)
        body = {"customer": "C2", "subject": "s", "description": "d", "category": "general", "severity": "low"}
        r = api.post("/api/tickets/", body, format="json")
        self.assertEqual(r.status_code, 400)
        # An out-of-scope customer gets the same error as one that does not exist,
        # so the response never reveals that C2 exists.
        ghost = api.post("/api/tickets/", {**body, "customer": "C999"}, format="json")
        self.assertEqual(ghost.status_code, 400)
        self.assertEqual([str(e).replace("C2", "X") for e in r.data["customer"]],
                         [str(e).replace("C999", "X") for e in ghost.data["customer"]])
        self.assertFalse(Ticket.objects.filter(subject="s").exists())
        ok = api.post("/api/tickets/", {**body, "customer": "C1"}, format="json")
        self.assertEqual(ok.status_code, 201)

    def test_agent_cannot_create_ticket_assigned_to_someone_else(self):
        r = client_for(self.a).post("/api/tickets/", {
            "customer": "C1", "subject": "s", "description": "d", "category": "general",
            "severity": "low", "assigned_to": self.b.pk}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_customer_management_is_manager_only(self):
        body = {"customer_id": "C9", "name": "New"}
        self.assertEqual(client_for(self.a).post("/api/customers/", body, format="json").status_code, 403)
        self.assertEqual(client_for(self.manager).post("/api/customers/", body, format="json").status_code, 201)
        self.assertEqual(client_for(self.a).patch(f"/api/customers/{self.c1.pk}/", {"name": "x"}, format="json").status_code, 403)

    def test_analytics_endpoints_are_scoped_to_the_agent(self):
        api = client_for(self.a)
        self.assertEqual(api.get("/api/dashboard/").data["total"], 1)
        workload = api.get("/api/workload/").data
        self.assertEqual([w["name"] for w in workload], ["agent_a"])
        radar = api.get("/api/sla/risk-radar/").data
        codes = {t["request_code"] for s in radar.values() for t in s["tickets"]}
        self.assertTrue(codes <= {self.ta.request_code})

    def test_sla_policy_is_admin_only(self):
        self.assertEqual(client_for(self.manager).get("/api/sla-policies/").status_code, 403)
        r = client_for(self.admin).post("/api/sla-policies/", {"priority": "high", "hours": 6}, format="json")
        self.assertEqual(r.status_code, 201)


# ------------------------------------------------------------------- filters
class FilteringAndPaginationTests(TestCase):
    def setUp(self):
        self.manager = make_user("mgr", "manager")
        self.agent = make_user("agent", "agent")
        c = make_customer("C1", name="Alice Example")
        make_ticket(c, self.agent, category="payment", severity="critical", impact="high", subject="Card failure")
        make_ticket(c, self.agent, category="login", status="resolved", resolution="x", subject="Login ok")
        make_ticket(c, None, category="billing", due_h=-5, subject="Invoice")
        self.api = client_for(self.manager)

    def subjects(self, query):
        return {t["subject"] for t in results(self.api.get("/api/tickets/" + query))}

    def test_filters(self):
        self.assertEqual(self.subjects("?category=payment"), {"Card failure"})
        self.assertEqual(self.subjects("?status=resolved"), {"Login ok"})
        self.assertEqual(self.subjects("?assigned_to=unassigned"), {"Invoice"})
        self.assertEqual(self.subjects(f"?assigned_to={self.agent.pk}"), {"Card failure", "Login ok"})
        self.assertEqual(self.subjects("?sla=breached"), {"Invoice"})
        self.assertEqual(self.subjects("?open=true"), {"Card failure", "Invoice"})
        self.assertEqual(self.subjects("?priority=critical"), {"Card failure"})

    def test_search_covers_code_subject_and_customer(self):
        self.assertEqual(self.subjects("?search=Card"), {"Card failure"})
        self.assertEqual(self.subjects("?search=Alice"), {"Card failure", "Login ok", "Invoice"})
        self.assertEqual(self.subjects("?search=C1"), {"Card failure", "Login ok", "Invoice"})
        self.assertEqual(self.subjects("?search=zzzz"), set())

    def test_default_order_is_most_urgent_first_and_pagination_works(self):
        c = make_customer("C2")
        for i in range(25):
            make_ticket(c, None, severity="low", subject=f"filler {i}")
        first = self.api.get("/api/tickets/").data
        self.assertEqual(first["count"], 28)
        self.assertEqual(len(first["results"]), 20)
        self.assertEqual(first["results"][0]["subject"], "Card failure")
        self.assertEqual(len(self.api.get("/api/tickets/?page=2").data["results"]), 8)


# ----------------------------------------------------------------- dashboard
class DashboardStatisticsTests(TestCase):
    def test_numbers_match_the_database(self):
        mgr = make_user("mgr", "manager")
        agent = make_user("agent", "agent")
        c = make_customer("C1")
        make_ticket(c, agent, severity="critical", impact="high", category="payment")   # critical, open
        make_ticket(c, agent, due_h=-3)                                                 # breached
        make_ticket(c, None, due_h=2)                                                   # at risk, unassigned
        make_ticket(c, agent, status="waiting_customer")
        make_ticket(c, agent, status="resolved", resolution="x")
        make_ticket(c, agent, status="closed", resolution="x")
        d = client_for(mgr).get("/api/dashboard/").data

        self.assertEqual(d["total"], 6)
        self.assertEqual(d["open"], 4)
        self.assertEqual(d["resolved"], 2)
        self.assertEqual(d["sla_breached"], 1)
        self.assertEqual(d["sla_at_risk"], 1)
        self.assertEqual(d["unassigned"], 1)
        self.assertEqual(d["critical"], Ticket.objects.filter(status__in=Ticket.OPEN_STATUSES, priority="critical").count())
        self.assertEqual(sum(d["by_status"].values()), d["total"])
        self.assertEqual(sum(d["by_priority"].values()), d["open"])
        self.assertEqual(sum(d["by_category"].values()), d["total"])
        row = [w for w in d["workload"] if w["name"] == "agent"][0]
        self.assertEqual((row["pending"], row["overdue"], row["resolved"]), (3, 1, 2))

    def test_empty_database_gives_zeros_not_errors(self):
        d = client_for(make_user("mgr", "manager")).get("/api/dashboard/").data
        self.assertEqual((d["total"], d["open"], d["sla_breached"]), (0, 0, 0))

    def test_risk_radar_sections(self):
        mgr = make_user("mgr", "manager")
        c = make_customer("C1")
        make_ticket(c, None, due_h=-3, subject="late")
        make_ticket(c, None, due_h=2, subject="soon")
        make_ticket(c, None, age_h=60, due_h=30, subject="old")
        r = client_for(mgr).get("/api/sla/risk-radar/").data
        self.assertEqual([t["subject"] for t in r["breached"]["tickets"]], ["late"])
        self.assertEqual([t["subject"] for t in r["at_risk"]["tickets"]], ["soon"])
        self.assertEqual([t["subject"] for t in r["long_waiting"]["tickets"]], ["old"])
        self.assertEqual(r["unassigned"]["count"], 3)


# ------------------------------------------------------------ import command
class ImportCommandTests(TestCase):
    CUSTOMER_HEADER = ["customer_id", "name", "email", "phone", "company", "account_details", "restrict_external_ai"]
    TICKET_HEADER = ["request_id", "customer_id", "subject", "description", "category", "severity",
                     "business_impact", "affected_customers", "priority", "assigned_to", "status",
                     "sla_deadline", "created_at", "resolution", "resolved_at", "reopen_count", "notes"]

    def setUp(self):
        make_user("agent_ben", "agent")
        self.dir = Path(tempfile.mkdtemp())

    def write(self, name, header, rows):
        path = self.dir / name
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
        return str(path)

    def customers_file(self):
        return self.write("c.csv", self.CUSTOMER_HEADER, [
            ["C101", "Maya", "maya@example.com", "", "Acme", "", "yes"],
            ["C102", "Liam", "liam@example.com", "", "Beta", "", "no"]])

    def ticket_row(self, code="REQ-1", customer="C101", **over):
        now = timezone.now()
        row = dict(zip(self.TICKET_HEADER, [code, customer, "Payment failed", "Card declined", "payment",
                                            "high", "medium", "1", "", "agent_ben", "open",
                                            (now + timedelta(hours=3)).isoformat(),
                                            (now - timedelta(hours=5)).isoformat(), "", "", "0", "Called customer|Escalated"]))
        row.update(over)
        return [row[h] for h in self.TICKET_HEADER]

    def run_import(self, tickets, customers=True):
        kw = {"requests": self.write("r.csv", self.TICKET_HEADER, tickets), "stdout": StringIO()}
        if customers:
            kw["customers"] = self.customers_file()
        call_command("import_data", **kw)
        return kw["stdout"].getvalue()

    def test_import_creates_valid_relationships(self):
        self.run_import([self.ticket_row("REQ-1"), self.ticket_row("REQ-2", "C102")])
        self.assertEqual(Customer.objects.count(), 2)
        t = Ticket.objects.get(request_code="REQ-1")
        self.assertEqual(t.customer.customer_id, "C101")
        self.assertEqual(t.assigned_to.username, "agent_ben")
        self.assertTrue(t.customer.restrict_external_ai)
        self.assertTrue(t.priority_reasons)                       # priority computed by the rules
        notes = AuditLog.objects.filter(entity_id=str(t.pk), action="note_added")
        self.assertEqual(notes.count(), 2)

    def test_importing_the_same_file_twice_creates_no_duplicates(self):
        rows = [self.ticket_row("REQ-1"), self.ticket_row("REQ-2", "C102")]
        self.run_import(rows)
        audit_before = AuditLog.objects.count()
        out = self.run_import(rows)
        self.assertEqual(Customer.objects.count(), 2)
        self.assertEqual(Ticket.objects.count(), 2)
        self.assertIn("unchanged   2", out)
        self.assertEqual(AuditLog.objects.count(), audit_before)  # nothing re-logged

    def test_changed_row_updates_instead_of_duplicating(self):
        self.run_import([self.ticket_row("REQ-1")])
        out = self.run_import([self.ticket_row("REQ-1", subject="Payment failed AGAIN")])
        self.assertEqual(Ticket.objects.count(), 1)
        self.assertEqual(Ticket.objects.get().subject, "Payment failed AGAIN")
        self.assertIn("updated   1", out)

    def test_invalid_file_is_rejected_and_nothing_is_written(self):
        rows = [self.ticket_row("REQ-1"),                                   # valid
                self.ticket_row("REQ-2", customer="C999"),                  # unknown customer
                self.ticket_row("REQ-3", assigned_to="agent_nobody"),       # unknown agent
                self.ticket_row("REQ-4", status="resolved"),                # resolved w/o resolution
                self.ticket_row("REQ-5", category="bogus")]                 # bad category
        with self.assertRaises(CommandError):
            self.run_import(rows)
        self.assertEqual(Ticket.objects.count(), 0)
        self.assertEqual(Customer.objects.count(), 0)

    def test_dry_run_writes_nothing(self):
        call_command("import_data", customers=self.customers_file(),
                     requests=self.write("r.csv", self.TICKET_HEADER, [self.ticket_row()]),
                     dry_run=True, stdout=StringIO())
        self.assertEqual(Ticket.objects.count(), 0)

    def test_demo_generator_output_imports_cleanly(self):
        out_dir = str(self.dir / "demo")
        call_command("generate_demo_data", output_dir=out_dir, stdout=StringIO())
        call_command("seed_users", stdout=StringIO())   # the CSV references these agents
        call_command("import_data", customers=out_dir + "/sample_customers.csv",
                     requests=out_dir + "/sample_requests.csv", stdout=StringIO())
        n = Ticket.objects.count()
        call_command("import_data", customers=out_dir + "/sample_customers.csv",
                     requests=out_dir + "/sample_requests.csv", stdout=StringIO())
        self.assertGreater(n, 40)
        self.assertEqual(Ticket.objects.count(), n)
        self.assertEqual(Customer.objects.filter(restrict_external_ai=True).count(), 2)


# ---------------------------------------------------------------- similarity
# Clearly similar wording. TF-IDF matches shared WORDS, so complaints that describe
# the same problem in different words are NOT reliably grouped (see the demo-data
# test below, which documents what it really finds).
PAYMENT_TEXTS = [
    ("Payment failed at checkout", "Card payment failed at checkout and the order was not placed."),
    ("Payment failed, order not placed", "Our card payment failed at checkout so the order was not placed."),
    ("Checkout payment error, order missing", "Payment error at checkout. The order was not placed after the card payment failed."),
    ("Card payment failed", "The card payment failed at checkout and the order is missing."),
]


class RecurringIssueAndDuplicateTests(TestCase):
    def test_demo_dataset_finds_the_payment_and_outage_groups(self):
        call_command("seed_users", stdout=StringIO())
        out = tempfile.mkdtemp()
        call_command("generate_demo_data", output_dir=out, stdout=StringIO())
        call_command("import_data", customers=out + "/sample_customers.csv",
                     requests=out + "/sample_requests.csv", stdout=StringIO())
        found = {i["category"]: i for i in find_recurring_issues(Ticket.objects.all())}
        self.assertIn("payment", found)
        self.assertIn("outage", found)
        payment = found["payment"]
        self.assertGreaterEqual(payment["count"], 5)
        self.assertGreaterEqual(payment["customer_count"], 5)
        subjects = [t.subject for t in payment["tickets"]]
        self.assertIn("Payment failed at checkout", subjects)
        self.assertNotIn("Question about payment methods", subjects)       # unrelated, not grouped
        self.assertGreaterEqual(found["outage"]["count"], 4)
        # Known limitation, asserted so nobody is surprised by it: a differently worded
        # report of the same problem is missed by keyword matching.
        self.assertNotIn("Payment confirmation not received", subjects)

    def test_similar_payment_complaints_across_customers_are_grouped(self):
        for i, (subject, desc) in enumerate(PAYMENT_TEXTS):
            make_ticket(make_customer(f"C{i}"), category="payment", subject=subject, description=desc)
        make_ticket(make_customer("C9"), category="payment", subject="Invoice address",
                    description="Please update the company address on my invoice.")
        issues = find_recurring_issues(Ticket.objects.all())
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0]["category"], "payment")
        self.assertEqual(issues[0]["count"], 4)
        self.assertEqual(issues[0]["customer_count"], 4)
        self.assertNotIn("Invoice address", [t.subject for t in issues[0]["tickets"]])
        self.assertIn("does not prove", issues[0]["suggestion"])

    def test_one_customer_repeating_themselves_is_not_a_recurring_issue(self):
        c = make_customer("C1")
        for subject, desc in PAYMENT_TEXTS[:3]:
            make_ticket(c, category="payment", subject=subject, description=desc)
        self.assertEqual(find_recurring_issues(Ticket.objects.all()), [])

    def test_resolved_tickets_are_not_part_of_recurring_groups(self):
        for i, (subject, desc) in enumerate(PAYMENT_TEXTS):
            make_ticket(make_customer(f"C{i}"), category="payment", subject=subject, description=desc,
                        status="resolved", resolution="fixed")
        self.assertEqual(find_recurring_issues(Ticket.objects.all()), [])

    def test_recurring_issues_endpoint_only_uses_the_agents_own_tickets(self):
        agent = make_user("agent", "agent")
        for i, (subject, desc) in enumerate(PAYMENT_TEXTS):
            make_ticket(make_customer(f"C{i}"), agent if i < 2 else None, category="payment",
                        subject=subject, description=desc)
        manager = make_user("mgr", "manager")
        self.assertEqual(len(client_for(manager).get("/api/recurring-issues/").data), 1)
        self.assertEqual(client_for(agent).get("/api/recurring-issues/").data, [])   # only 2 of 4 visible

    def test_duplicates_same_customer_only(self):
        c = make_customer("C1")
        a = make_ticket(c, category="billing", subject="Invoice shows wrong company address",
                        description="Our invoice shows an old company address. Please correct it.")
        b = make_ticket(c, category="billing", subject="Invoice has the wrong company address",
                        description="The latest invoice still shows the old company address.")
        other = make_customer("C2")
        make_ticket(other, category="billing", subject="Invoice has the wrong company address",
                    description="The latest invoice still shows the old company address.")
        pairs = find_duplicates(Ticket.objects.all())
        self.assertEqual(len(pairs), 1)
        self.assertEqual({t.pk for t in pairs[0]["tickets"]}, {a.pk, b.pk})


class RecommendationAndEscalationTests(TestCase):
    def setUp(self):
        self.manager = make_user("mgr", "manager")
        self.busy = make_user("busy", "agent")
        self.free = make_user("free", "agent")
        self.c = make_customer("C1")
        for _ in range(3):
            make_ticket(self.c, self.busy)

    def test_recommendation_prefers_the_less_loaded_agent(self):
        t = make_ticket(self.c, None, category="payment")
        recs = client_for(self.manager).get(f"/api/tickets/{t.pk}/recommend_agent/").data
        self.assertEqual(recs[0]["name"], "free")
        self.assertEqual(recs[-1]["name"], "busy")
        t.refresh_from_db()
        self.assertIsNone(t.assigned_to)          # recommending never assigns

    def test_escalations_flag_breached_critical_unassigned(self):
        t = make_ticket(self.c, None, severity="critical", impact="high", due_h=-4, category="payment")
        make_ticket(self.c, self.free, due_h=40)       # healthy ticket, should not be flagged
        rows = client_for(self.manager).get("/api/escalations/").data
        flagged = {r["ticket"]["request_code"]: r for r in rows}
        self.assertIn(t.request_code, flagged)
        self.assertEqual(flagged[t.request_code]["level"], "urgent")
        self.assertEqual(len(rows), 1)
        t.refresh_from_db()
        self.assertEqual(t.status, "open")        # flags never change the ticket
