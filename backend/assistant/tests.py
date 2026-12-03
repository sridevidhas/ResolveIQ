from unittest import mock

from django.test import TestCase, override_settings

from assistant import llm
from assistant.models import KnowledgeArticle
from assistant.privacy import mask_pii
from audit.models import AuditLog
from tickets.models import Ticket
from tickets.testing import client_for, make_customer, make_ticket, make_user

AI_ON = dict(AI_ENABLED=True, AI_BASE_URL="https://llm.invalid", AI_AUTH_TOKEN="secret-token-value",
             AI_MODEL="some-model")


def ask(user, question):
    r = client_for(user).post("/api/assistant/ask/", {"question": question}, format="json")
    assert r.status_code == 200, r.data
    return r.data


class CopilotBase(TestCase):
    def setUp(self):
        self.manager = make_user("mgr", "manager")
        self.a = make_user("agent_a", "agent")
        self.b = make_user("agent_b", "agent")
        self.c1 = make_customer("C101", name="Maya Fernandez", email="maya@private.example.com")
        self.c2 = make_customer("C102", name="Liam OConnor")
        self.ta = make_ticket(self.c1, self.a, severity="critical", impact="high", category="payment",
                              due_h=-4, subject="Payment failed at checkout",
                              description="Card failed. Email me at maya@private.example.com or call +1 555 0142.")
        self.tb = make_ticket(self.c2, self.b, severity="critical", impact="high", category="payment",
                              due_h=-4, subject="Amount deducted but order missing")
        self.low = make_ticket(self.c2, self.b, severity="low", subject="General question", due_h=40)


class AccessAndGroundingTests(CopilotBase):
    def test_requires_authentication(self):
        from rest_framework.test import APIClient
        r = APIClient().post("/api/assistant/ask/", {"question": "critical"}, format="json")
        self.assertEqual(r.status_code, 401)

    def test_empty_or_oversized_question_rejected(self):
        api = client_for(self.manager)
        self.assertEqual(api.post("/api/assistant/ask/", {"question": "  "}, format="json").status_code, 400)
        self.assertEqual(api.post("/api/assistant/ask/", {"question": "x" * 501}, format="json").status_code, 400)

    def test_manager_sees_all_critical_requests_with_evidence(self):
        r = ask(self.manager, "Show all critical requests")
        self.assertEqual(r["intent"], "critical")
        self.assertEqual(set(r["request_codes"]), {self.ta.request_code, self.tb.request_code})
        ev = {e["request_code"]: e for e in r["evidence"]}[self.ta.request_code]
        self.assertEqual(ev["status"], "open")
        self.assertEqual(ev["priority"], "critical")
        self.assertTrue(ev["created_at"] and ev["updated_at"] and ev["sla"])
        self.assertIn(self.ta.request_code, r["answer"])
        self.assertEqual(r["method"], "database")

    def test_agent_only_gets_their_own_tickets_from_the_copilot(self):
        r = ask(self.a, "Show all critical requests")
        self.assertEqual(r["request_codes"], [self.ta.request_code])
        self.assertNotIn(self.tb.request_code, r["answer"])

    def test_agent_cannot_pull_another_customers_data_by_asking_for_it(self):
        for question in ("What are the unresolved requests for customer C102?",
                         "Summarise the support history of customer C102",
                         "unresolved requests for c102"):
            r = ask(self.a, question)
            self.assertEqual(r["request_codes"], [], question)
            self.assertEqual(r["evidence"], [], question)
            self.assertNotIn("Liam", r["answer"], question)
            self.assertNotIn(self.tb.request_code, r["answer"], question)

    def test_out_of_scope_and_nonexistent_customers_get_the_same_answer(self):
        out_of_scope = ask(self.a, "unresolved requests for customer C102")["answer"]
        ghost = ask(self.a, "unresolved requests for customer C999")["answer"]
        self.assertEqual(out_of_scope.replace("C102", "X"), ghost.replace("C999", "X"))

    def test_customer_unresolved_matches_the_database(self):
        make_ticket(self.c2, self.b, status="resolved", resolution="done", subject="Old")
        r = ask(self.manager, "What are the unresolved requests for customer C102?")
        expected = set(Ticket.objects.filter(customer=self.c2, status__in=Ticket.OPEN_STATUSES)
                       .values_list("request_code", flat=True))
        self.assertEqual(set(r["request_codes"]), expected)
        self.assertEqual(len(expected), 2)

    def test_sla_breached_and_exact_category_counts(self):
        r = ask(self.manager, "Which requests have breached their SLA?")
        self.assertEqual(set(r["request_codes"]), {self.ta.request_code, self.tb.request_code})
        r = ask(self.manager, "Are there any open payment-related complaints?")
        self.assertEqual(r["intent"], "category_open")
        self.assertIn("Open payment requests: 2", r["answer"])

    def test_workload_answer_names_the_busiest_agent_from_real_counts(self):
        r = ask(self.manager, "Which support agent has the highest workload?")
        self.assertIn("agent_b has the highest pending workload: 2 pending", r["answer"])
        self.assertEqual({w["name"]: w["pending"] for w in r["workload"]}, {"agent_a": 1, "agent_b": 2})
        agent_view = ask(self.a, "Which support agent has the highest workload?")
        self.assertEqual([w["name"] for w in agent_view["workload"]], ["agent_a"])

    def test_empty_results_say_so_instead_of_inventing(self):
        Ticket.objects.all().delete()
        r = ask(self.manager, "Which requests have breached their SLA?")
        self.assertEqual(r["request_codes"], [])
        self.assertIn("No open requests have breached their SLA", r["answer"])

    def test_unknown_question_falls_back_without_inventing_records(self):
        r = ask(self.manager, "What is the weather in Paris?")
        self.assertEqual(r["intent"], "unknown")
        self.assertEqual(r["evidence"], [])
        self.assertIn("can't answer", r["answer"])
        self.assertTrue(r["suggestions"])

    def test_recurring_issue_answer_is_cautious(self):
        for i in range(3):
            make_ticket(make_customer(f"C2{i}"), category="payment",
                        subject="Payment failed at checkout",
                        description="Card payment fails at checkout and no order is placed.")
        r = ask(self.manager, "Are multiple customers reporting similar payment problems?")
        self.assertEqual(r["intent"], "recurring")
        self.assertEqual(r["method"], "database+tfidf")
        self.assertIn("does not prove a common root cause", r["answer"])
        self.assertGreaterEqual(len(r["request_codes"]), 3)

    def test_every_response_states_how_fresh_it_is(self):
        r = ask(self.manager, "Show all critical requests")
        self.assertIn("generated_at", r["freshness"])


class KnowledgeBaseTests(CopilotBase):
    def setUp(self):
        super().setUp()
        self.article = KnowledgeArticle.objects.create(
            title="Payment failed or amount deducted", category="payment", tags="payment,refund",
            content="Check the gateway logs and refund the customer if the order was not created.")

    def test_copilot_attaches_relevant_articles(self):
        r = ask(self.manager, "Are there any open payment-related complaints?")
        self.assertEqual([a["title"] for a in r["knowledge"]], [self.article.title])

    def test_how_to_question_uses_the_knowledge_base(self):
        r = ask(self.a, "how to handle a refund when payment was deducted")
        self.assertEqual(r["intent"], "knowledge")
        self.assertEqual(r["evidence"], [])

    def test_agents_can_read_and_add_but_not_delete(self):
        api = client_for(self.a)
        self.assertEqual(api.get("/api/knowledge/?search=refund").data["count"], 1)
        created = api.post("/api/knowledge/", {"title": "New tip", "category": "general", "content": "Be kind."},
                           format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(api.post("/api/knowledge/", {"title": "", "content": ""}, format="json").status_code, 400)
        self.assertEqual(api.delete(f"/api/knowledge/{self.article.pk}/").status_code, 403)
        self.assertEqual(client_for(self.manager).delete(f"/api/knowledge/{self.article.pk}/").status_code, 204)


class AuditTests(CopilotBase):
    def test_each_query_is_logged_with_masked_question_and_request_ids(self):
        ask(self.a, "Contact me at agent@private.example.com about critical requests")
        log = AuditLog.objects.get(action="ai_query")
        self.assertEqual(log.actor, self.a)
        self.assertEqual(log.details["intent"], "critical")
        self.assertEqual(log.details["request_codes"], [self.ta.request_code])
        self.assertNotIn("agent@private.example.com", log.details["question"])
        self.assertFalse(log.details["external_ai_used"])


class PrivacyTests(CopilotBase):
    def test_mask_pii(self):
        text = "Mail maya@private.example.com or call +1 555 0142 about PAY-502 and REQ-1001."
        masked = mask_pii(text)
        self.assertNotIn("maya@private.example.com", masked)
        self.assertNotIn("555 0142", masked)
        self.assertIn("PAY-502", masked)
        self.assertIn("REQ-1001", masked)

    def test_disabled_ai_gives_database_summary_with_a_clear_note(self):
        with mock.patch("assistant.service.llm.complete") as complete:
            r = ask(self.manager, "Summarise the support history of customer C101")
        complete.assert_not_called()
        self.assertEqual(r["intent"], "customer_summary")
        self.assertEqual(r["method"], "database")
        self.assertFalse(r["ai"]["used"])
        self.assertIn("disabled", r["ai"]["note"])
        self.assertIn(self.ta.request_code, r["answer"])

    @override_settings(**AI_ON)
    def test_restricted_customer_data_is_never_sent_to_the_ai(self):
        self.c1.restrict_external_ai = True
        self.c1.save()
        with mock.patch("assistant.service.llm.complete") as complete:
            r = ask(self.manager, "Summarise the support history of customer C101")
        complete.assert_not_called()
        self.assertFalse(r["ai"]["used"])
        self.assertIn("restricted from external AI", r["ai"]["note"])
        self.assertEqual(r["method"], "database")
        self.assertIn(self.ta.request_code, r["answer"])      # still answered, from the database

    @override_settings(**AI_ON)
    def test_unrestricted_summary_sends_only_masked_minimum_data(self):
        with mock.patch("assistant.service.llm.complete", return_value="AI SUMMARY TEXT") as complete:
            r = ask(self.manager, "Summarise the support history of customer C101")
        complete.assert_called_once()
        system_prompt, payload = complete.call_args[0][:2]
        self.assertNotIn("maya@private.example.com", payload)
        self.assertNotIn("555 0142", payload)
        self.assertNotIn("Maya", payload)                     # customer name never leaves
        self.assertNotIn(self.c2.customer_id, payload)        # only this customer's records
        self.assertNotIn(self.tb.request_code, payload)
        self.assertIn(self.ta.request_code, payload)
        self.assertTrue(r["ai"]["used"])
        self.assertEqual(r["method"], "database+claude")
        self.assertTrue(r["answer"].startswith("AI SUMMARY TEXT"))
        self.assertIn(self.ta.request_code, r["answer"])      # database facts shown beside it
        log = AuditLog.objects.get(action="ai_query")
        self.assertTrue(log.details["external_ai_used"])

    @override_settings(**AI_ON)
    def test_ai_failure_falls_back_to_the_database_summary(self):
        with mock.patch("assistant.service.llm.complete", side_effect=llm.LLMUnavailable("The AI service timed out.")):
            r = ask(self.manager, "Summarise the support history of customer C101")
        self.assertFalse(r["ai"]["used"])
        self.assertIn("timed out", r["ai"]["note"])
        self.assertIn("database-generated summary", r["ai"]["note"])
        self.assertIn(self.ta.request_code, r["answer"])
        self.assertNotIn("secret-token-value", str(r))

    @override_settings(**AI_ON)
    def test_agent_cannot_trigger_an_ai_summary_of_a_customer_they_cannot_see(self):
        with mock.patch("assistant.service.llm.complete") as complete:
            ask(self.a, "Summarise the support history of customer C102")
        complete.assert_not_called()

    def test_status_endpoint_reports_ai_off_and_leaks_nothing_else(self):
        r = client_for(self.a).get("/api/assistant/status/")
        self.assertFalse(r.data["external_ai_enabled"])
        self.assertEqual(set(r.data), {"external_ai_enabled", "supported_questions"})


class LLMClientTests(TestCase):
    def test_not_configured_by_default(self):
        self.assertFalse(llm.is_configured())
        with self.assertRaises(llm.LLMUnavailable):
            llm.complete("system", "user")

    @override_settings(**AI_ON)
    def test_errors_become_safe_messages_without_credentials(self):
        import requests
        cases = [(requests.Timeout(), "timed out"), (requests.ConnectionError("https://llm.invalid"), "could not be reached")]
        for exc, expected in cases:
            with mock.patch("assistant.llm.requests.post", side_effect=exc):
                with self.assertRaises(llm.LLMUnavailable) as ctx:
                    llm.complete("s", "u")
            self.assertIn(expected, str(ctx.exception))
            self.assertNotIn("secret-token-value", str(ctx.exception))
            self.assertNotIn("llm.invalid", str(ctx.exception))
        for status, expected in ((429, "rate-limited"), (500, "error (500)")):
            with mock.patch("assistant.llm.requests.post", return_value=mock.Mock(status_code=status)):
                with self.assertRaises(llm.LLMUnavailable) as ctx:
                    llm.complete("s", "u")
            self.assertIn(expected, str(ctx.exception))

    @override_settings(**AI_ON)
    def test_success_parses_the_text_block(self):
        ok = mock.Mock(status_code=200)
        ok.json.return_value = {"content": [{"type": "text", "text": " Hello "}]}
        with mock.patch("assistant.llm.requests.post", return_value=ok) as post:
            self.assertEqual(llm.complete("s", "u"), "Hello")
        self.assertEqual(post.call_args.kwargs["timeout"], 20)
