from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from tickets.testing import PASSWORD, client_for, make_user


class AuthenticationTests(TestCase):
    def setUp(self):
        self.agent = make_user("agent_x", "agent")
        self.api = APIClient()

    def login(self, identifier, password=PASSWORD):
        return self.api.post("/api/auth/login/", {"username": identifier, "password": password},
                             format="json")

    def test_login_returns_jwt_tokens_and_role(self):
        r = self.login("agent_x")
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.data)
        self.assertIn("refresh", r.data)
        self.assertEqual(r.data["user"]["role"], "agent")

    def test_login_with_email(self):
        self.assertEqual(self.login("agent_x@example.com").status_code, 200)
        self.assertEqual(self.login("AGENT_X@EXAMPLE.COM").status_code, 200)

    def test_wrong_password_rejected(self):
        self.assertEqual(self.login("agent_x", "wrong").status_code, 401)

    def test_inactive_user_cannot_login(self):
        User.objects.filter(pk=self.agent.pk).update(is_active=False)
        self.assertEqual(self.login("agent_x").status_code, 401)

    def test_api_requires_token(self):
        for url in ("/api/tickets/", "/api/customers/", "/api/dashboard/", "/api/auth/me/",
                    "/api/knowledge/", "/api/recurring-issues/"):
            self.assertEqual(self.api.get(url).status_code, 401, url)
        self.assertEqual(self.api.post("/api/assistant/ask/", {"question": "hi"}, format="json").status_code, 401)

    def test_token_grants_access_and_refresh_works(self):
        r = self.login("agent_x")
        self.api.credentials(HTTP_AUTHORIZATION="Bearer " + r.data["access"])
        self.assertEqual(self.api.get("/api/auth/me/").data["username"], "agent_x")
        new = APIClient().post("/api/auth/refresh/", {"refresh": r.data["refresh"]}, format="json")
        self.assertEqual(new.status_code, 200)
        self.assertIn("access", new.data)

    def test_garbage_token_rejected(self):
        self.api.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
        self.assertEqual(self.api.get("/api/tickets/").status_code, 401)

    def test_superuser_is_always_admin_role(self):
        u = User.objects.create_superuser("root_x", "r@example.com", PASSWORD)
        self.assertEqual(u.role, "admin")


class UserManagementPermissionTests(TestCase):
    def setUp(self):
        self.admin = make_user("admin_x", "admin")
        self.manager = make_user("mgr_x", "manager")
        self.agent = make_user("agent_x", "agent")

    def test_only_admin_can_list_or_create_users(self):
        self.assertEqual(client_for(self.admin).get("/api/users/").status_code, 200)
        for user in (self.manager, self.agent):
            self.assertEqual(client_for(user).get("/api/users/").status_code, 403)
            r = client_for(user).post("/api/users/", {"username": "n", "password": "Abcdefgh-123",
                                                      "role": "admin"}, format="json")
            self.assertEqual(r.status_code, 403)

    def test_admin_creates_user_with_hashed_password(self):
        r = client_for(self.admin).post("/api/users/", {
            "username": "new_agent", "password": "Abcdefgh-123", "role": "agent"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertNotIn("password", r.data)
        user = User.objects.get(username="new_agent")
        self.assertNotEqual(user.password, "Abcdefgh-123")
        self.assertTrue(user.check_password("Abcdefgh-123"))

    def test_agents_list_for_managers_only(self):
        r = client_for(self.manager).get("/api/users/agents/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([a["username"] for a in r.data], ["agent_x"])
        self.assertEqual(client_for(self.agent).get("/api/users/agents/").status_code, 403)
