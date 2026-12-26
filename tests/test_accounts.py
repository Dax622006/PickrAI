"""
tests/test_accounts.py
Profile (username + password) registration/login stored in the database, and admin access.
"""
import os
import sqlite3
import sys
import unittest
import uuid

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import app
from backend import admin_auth
from database.database import get_db_path
from database.seed_data import seed_database

os.environ["EMAIL_VERIFICATION"] = "off"   # these tests cover the password flow only


def uname():
    return "u_" + uuid.uuid4().hex[:10]


class TestAccounts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        seed_database(verbose=False)

    def setUp(self):
        self.client = app.test_client()
        admin_auth._failures.clear()
        from backend.routes import user_routes
        user_routes._failures.clear()

    def register(self, client, username, password="secret1"):
        return client.post("/api/users/register", json={"username": username, "password": password})

    def test_register_stores_row_with_hashed_password(self):
        name = uname()
        res = self.register(self.client, name, "my-password")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.get_json()["user"]["username"], name)
        self.assertNotIn("password_hash", res.get_json()["user"])
        con = sqlite3.connect(get_db_path())
        row = con.execute("SELECT username, password_hash FROM users WHERE username = ?", (name,)).fetchone()
        con.close()
        self.assertIsNotNone(row)                      # really in the database
        self.assertNotIn("my-password", row[1])        # never stored in plain text
        self.assertTrue(row[1].startswith(("pbkdf2:", "scrypt:")))

    def test_duplicate_username_rejected_case_insensitive(self):
        name = uname()
        self.assertEqual(self.register(self.client, name).status_code, 201)
        other = app.test_client()                      # a second person
        res = self.register(other, name)
        self.assertEqual(res.status_code, 409)
        self.assertIn("already exists", res.get_json()["error"]["message"])
        self.assertEqual(self.register(other, name.upper()).status_code, 409)
        con = sqlite3.connect(get_db_path())
        n = con.execute("SELECT COUNT(*) FROM users WHERE username = ? COLLATE NOCASE", (name,)).fetchone()[0]
        con.close()
        self.assertEqual(n, 1)

    def test_availability_endpoint(self):
        name = uname()
        self.assertTrue(self.client.get(f"/api/users/username-available?username={name}").get_json()["available"])
        self.register(self.client, name)
        self.assertFalse(self.client.get(f"/api/users/username-available?username={name}").get_json()["available"])

    def test_admin_name_cannot_be_registered(self):
        self.assertEqual(self.register(self.client, "admin").status_code, 409)
        self.assertEqual(self.register(self.client, "Admin").status_code, 409)

    def test_validation(self):
        self.assertEqual(self.register(self.client, "ab").status_code, 400)
        self.assertEqual(self.register(self.client, "bad name!").status_code, 400)
        self.assertEqual(self.register(self.client, uname(), "123").status_code, 400)
        self.assertEqual(self.client.post("/api/users/register", data="x").status_code, 400)

    def test_login_logout_and_session(self):
        name = uname()
        self.register(app.test_client(), name, "pass-123")
        c = app.test_client()
        self.assertEqual(c.get("/api/users/me").status_code, 401)
        bad = c.post("/api/users/login", json={"username": name, "password": "wrong"})
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(c.post("/api/users/login", json={"username": "nobody_x", "password": "pass-123"}).status_code, 401)
        ok = c.post("/api/users/login", json={"username": name.upper(), "password": "pass-123"})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.get_json()["role"], "user")
        self.assertEqual(c.get("/api/users/me").get_json()["user"]["username"], name)
        c.post("/api/users/logout", json={})
        self.assertEqual(c.get("/api/users/me").status_code, 401)

    def test_user_cannot_reach_admin(self):
        self.register(self.client, uname())
        self.assertEqual(self.client.get("/api/admin/overview").status_code, 401)
        self.assertEqual(self.client.get("/admin").status_code, 302)

    def test_user_endpoints_never_leak_password_hash(self):
        user = self.register(self.client, uname()).get_json()["user"]
        res = self.client.get(f"/api/users/{user['user_id']}")
        self.assertNotIn("password_hash", res.get_json()["user"])

    def test_admin_logs_in_from_profile_form_and_sees_registered_users(self):
        name = uname()
        self.register(app.test_client(), name)
        user, pw = admin_auth._credentials()[0], os.environ.get("TEST_ADMIN_PASSWORD")
        if not pw:
            os.environ["ADMIN_PASSWORD_HASH"] = admin_auth.generate_password_hash("test-admin-pass")
            os.environ["ADMIN_USERNAME"] = "admin"
            pw, user = "test-admin-pass", "admin"
        try:
            res = self.client.post("/api/users/login", json={"username": user, "password": pw})
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.get_json()["role"], "admin")
            self.assertEqual(res.get_json()["redirect"], "/admin")
            page = self.client.get("/admin")
            self.assertEqual(page.status_code, 200)
            html = page.get_data(as_text=True)
            self.assertNotIn('id="nav-links"', html)       # no end-user navigation on the admin page
            self.assertNotIn('id="user-chip"', html)
            data = self.client.get("/api/admin/overview").get_json()["overview"]
            self.assertIn(name, [u["username"] for u in data["users"]])
            self.assertNotIn("password_hash", str(data))
            self.assertNotIn("email", data["users"][0])
            self.assertEqual(set(data["kpis"]), {"total_users", "total_recommendation_sessions", "total_feedback_submissions"})
        finally:
            os.environ.pop("ADMIN_PASSWORD_HASH", None)
            os.environ.pop("ADMIN_USERNAME", None)

    def test_old_database_is_migrated(self):
        import tempfile
        from database.database import init_db
        path = os.path.join(tempfile.mkdtemp(), "old.db")
        con = sqlite3.connect(path)
        con.execute("CREATE TABLE users (user_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT UNIQUE, created_at TIMESTAMP, updated_at TIMESTAMP)")
        con.execute("INSERT INTO users (name) VALUES ('legacy')")
        con.commit(); con.close()
        init_db(path)
        con = sqlite3.connect(path)
        cols = {r[1] for r in con.execute("PRAGMA table_info(users)")}
        con.close()
        self.assertTrue({"username", "password_hash"} <= cols)


if __name__ == "__main__":
    unittest.main()
