"""
tests/test_security.py
One person cannot act on another's account, and no admin password ships in the code.
"""
import os
import sys
import unittest
import uuid
from unittest import mock

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import app
from backend import admin_auth
from backend.services.user_service import UserService
from database.seed_data import seed_database


class TestAccountAccess(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        seed_database(verbose=False)
        cls.victim = UserService.register("s_" + uuid.uuid4().hex[:10], "secret1")["user_id"]
        cls.other = UserService.register("s_" + uuid.uuid4().hex[:10], "secret1")["user_id"]

    def calls(self, client):
        v = self.victim
        return [
            client.get(f"/api/saved-tools?user_id={v}"),
            client.post("/api/saved-tools", json={"user_id": v, "tool_id": 5}),
            client.delete(f"/api/saved-tools/5?user_id={v}"),
            client.get(f"/api/users/{v}/preferences"),
            client.put(f"/api/users/{v}/preferences", json={"preferred_pricing": "Free"}),
            client.post("/api/feedback", json={"user_id": v, "tool_id": 5, "rating": 1}),
        ]

    def test_signed_out_visitor_is_refused(self):
        self.assertEqual([r.status_code for r in self.calls(app.test_client())], [401] * 6)

    def test_another_user_is_refused(self):
        client = app.test_client()
        with client.session_transaction() as s:
            s["user_id"] = self.other
        self.assertEqual([r.status_code for r in self.calls(client)], [403] * 6)

    def test_owner_is_allowed(self):
        client = app.test_client()
        with client.session_transaction() as s:
            s["user_id"] = self.victim
        self.assertTrue(all(r.status_code < 400 for r in self.calls(client)))

    def test_admin_login_is_off_without_a_configured_hash(self):
        with mock.patch.dict(os.environ, {"ADMIN_PASSWORD_HASH": ""}):
            self.assertFalse(admin_auth.verify_credentials("admin", ""))
            self.assertFalse(admin_auth.verify_credentials("admin", "anything"))


if __name__ == "__main__":
    unittest.main()
