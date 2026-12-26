"""
tests/test_email_verification.py
Emailed one-time codes for sign-up and login. No real email is sent.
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
from backend.routes import user_routes
from backend.services import otp_service
from backend.services.user_service import UserService
from database.seed_data import seed_database


class TestEmailVerification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        seed_database(verbose=False)

    def setUp(self):
        env = mock.patch.dict(os.environ, {"EMAIL_VERIFICATION": "on", "MAIL_USERNAME": "x@example.com", "MAIL_PASSWORD": "x"})
        send = mock.patch("backend.services.email_service.send_code")
        env.start()
        self.send = send.start()
        self.addCleanup(env.stop)
        self.addCleanup(send.stop)
        otp_service.reset()
        user_routes._failures.clear()
        self.client = app.test_client()
        self.name = "v_" + uuid.uuid4().hex[:10]
        self.email = self.name + "@example.com"

    def post(self, path, **body):
        return self.client.post("/api/users/" + path, json=body)

    def code(self):
        return self.send.call_args[0][1]

    def sign_up(self):
        return self.post("register", username=self.name, password="secret1", email=self.email)

    def signed_in(self):
        return self.client.get("/api/users/me").status_code == 200

    def test_account_exists_only_after_the_right_code(self):
        res = self.sign_up()
        self.assertEqual(res.status_code, 202)
        self.assertNotIn(self.code(), res.get_data(as_text=True))
        self.assertFalse(UserService.username_exists(self.name))
        self.assertFalse(self.signed_in())
        pid = res.get_json()["pending_id"]
        wrong = "000000" if self.code() != "000000" else "111111"
        self.assertEqual(self.post("verify", pending_id=pid, code=wrong).status_code, 400)
        self.assertEqual(self.post("verify", pending_id=pid, code=self.code()).status_code, 201)
        self.assertTrue(self.signed_in())
        self.assertEqual(self.post("verify", pending_id=pid, code=self.code()).status_code, 410)  # single use

    def test_login_needs_a_code(self):
        pid = self.sign_up().get_json()["pending_id"]
        self.post("verify", pending_id=pid, code=self.code())
        self.post("logout")
        res = self.post("login", username=self.name, password="secret1", email="attacker@example.com")
        self.assertEqual(res.status_code, 202)
        self.assertEqual(self.send.call_args[0][0], self.email)   # always the stored address
        self.assertFalse(self.signed_in())
        self.assertEqual(self.post("verify", pending_id=res.get_json()["pending_id"], code=self.code()).status_code, 200)
        self.assertTrue(self.signed_in())

    def test_old_account_adds_email_at_login(self):
        UserService.register(self.name, "secret1")
        res = self.post("login", username=self.name, password="secret1")
        self.assertTrue(res.get_json()["email_required"])
        self.assertFalse(self.signed_in())
        res = self.post("login", username=self.name, password="secret1", email=self.email)
        done = self.post("verify", pending_id=res.get_json()["pending_id"], code=self.code())
        self.assertEqual(done.get_json()["user"]["email"], self.email)

    def test_wrong_password_sends_nothing(self):
        UserService.register(self.name, "secret1")
        self.assertEqual(self.post("login", username=self.name, password="nope123", email=self.email).status_code, 401)
        self.send.assert_not_called()

    def test_five_wrong_codes_cancel_the_request(self):
        pid = self.sign_up().get_json()["pending_id"]
        right = self.code()
        wrong = "000000" if right != "000000" else "111111"
        for _ in range(5):
            self.post("verify", pending_id=pid, code=wrong)
        self.assertEqual(self.post("verify", pending_id=pid, code=right).status_code, 410)

    def test_expired_code_and_resend_cooldown(self):
        pid = self.sign_up().get_json()["pending_id"]
        self.assertEqual(self.post("resend", pending_id=pid).status_code, 429)
        otp_service._pending[pid]["sent_at"] -= 61
        self.assertEqual(self.post("resend", pending_id=pid).status_code, 200)
        otp_service._pending[pid]["expires"] = 0
        self.assertEqual(self.post("verify", pending_id=pid, code=self.code()).status_code, 410)

    def test_send_limit_and_mail_failure(self):
        for _ in range(5):
            self.assertEqual(self.sign_up().status_code, 202)
        self.assertEqual(self.sign_up().status_code, 429)
        otp_service.reset()
        self.send.side_effect = OSError("down")
        self.assertEqual(self.sign_up().status_code, 502)

    def test_email_is_private_and_unique(self):
        pid = self.sign_up().get_json()["pending_id"]
        uid = self.post("verify", pending_id=pid, code=self.code()).get_json()["user"]["user_id"]
        self.assertNotIn("email", app.test_client().get(f"/api/users/{uid}").get_json()["user"])
        other = self.post("register", username=self.name + "b", password="secret1", email=self.email.upper())
        self.assertEqual(other.status_code, 409)


if __name__ == "__main__":
    unittest.main()
