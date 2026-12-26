"""
tests/test_frontend.py
Focused tests for the server-rendered frontend. These tests never touch the database.

Covers:
 - every page route renders (HTTP 200) with the right active navigation item
 - every /static asset referenced by a page exists and is non-empty
 - static/js/api.js response normalization (root-level AND nested `data` payloads, errors)
 - every endpoint called by api.js exists in the Flask URL map (method + path)
"""

import json
import os
import re
import shutil
import subprocess
import sys
import unittest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import app  # noqa: E402

PAGES = {
    "/": "Dashboard", "/recommend": "Recommend", "/result": "Recommend", "/tools": "Tools",
    "/compare": "Compare", "/history": "History", "/saved": "Saved", "/feedback": "Feedback",
    "/analytics": "Analytics", "/about": "About",
}
API_JS = os.path.join(PROJECT_ROOT, "static", "js", "api.js")


class TestPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = app.test_client()

    def test_all_pages_render_with_active_nav(self):
        for url, label in PAGES.items():
            with self.subTest(url=url):
                res = self.client.get(url)
                self.assertEqual(res.status_code, 200)
                html = res.get_data(as_text=True)
                self.assertIn("<main", html)
                self.assertRegex(html, r'aria-current="page">\s*' + label)

    def test_static_assets_resolve_and_are_not_empty(self):
        seen = set()
        for url in PAGES:
            seen |= set(re.findall(r'(?:href|src)="(/static/[^"]+)"', self.client.get(url).get_data(as_text=True)))
        self.assertTrue(any(a.endswith("api.js") for a in seen))
        for asset in sorted(seen):
            with self.subTest(asset=asset):
                res = self.client.get(asset)
                try:
                    self.assertEqual(res.status_code, 200)
                    self.assertGreater(len(res.data), 0)
                finally:
                    res.close()

    def test_api_namespace_untouched_by_pages(self):
        self.assertEqual(self.client.get("/api/health").status_code, 200)
        self.assertEqual(self.client.get("/definitely-not-a-page").status_code, 404)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class TestApiJsNormalization(unittest.TestCase):
    """Runs static/js/api.js in a Node VM with a fake fetch and checks both response shapes."""

    HARNESS = r"""
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[1], 'utf8');
function run(status, bodyText, call) {
  const ctx = { window: {}, setTimeout, clearTimeout, URL, encodeURIComponent, JSON, Promise,
    fetch: async (url, init) => ({ ok: status < 400, status, text: async () => bodyText, _url: url, _init: init }) };
  ctx.window = ctx; vm.createContext(ctx); vm.runInContext(src, ctx);
  return call(ctx.API).then(r => ({ ok: r }), e => ({ err: { name: e.name, message: e.message, status: e.status, code: e.code } }));
}
(async () => {
  const out = {};
  out.root = await run(200, JSON.stringify({ success: true, tools: [{ tool_id: 1 }], count: 1 }), a => a.tools());
  out.nested = await run(200, JSON.stringify({ success: true, data: { session_id: 4, items: [1, 2] } }), a => a.session(4));
  out.nestedList = await run(200, JSON.stringify({ success: true, data: [1, 2, 3] }), a => a.tools());
  out.err404 = await run(404, JSON.stringify({ success: false, error: { code: 'NOT_FOUND', message: 'nope' } }), a => a.tool(9));
  out.html500 = await run(500, '<html>boom</html>', a => a.tools());
  out.badJson = await run(200, 'not json', a => a.tools());
  out.softFail = await run(200, JSON.stringify({ success: false, error: { code: 'X', message: 'soft' } }), a => a.tools());
  const urls = [];
  const ctx2 = { setTimeout, clearTimeout, URL, encodeURIComponent, JSON, Promise,
    fetch: async (url, init) => { urls.push([init.method, url]); return { ok: true, status: 200, text: async () => '{"success":true}' }; } };
  ctx2.window = ctx2; vm.createContext(ctx2); vm.runInContext(src, ctx2);
  const A = ctx2.API;
  await A.compare([1, 2, 3]); await A.removeSaved(5, 7); await A.saveTool(5, 7); await A.history({ user_id: 3, limit: 10 });
  await A.tools({ search: 'x y', category: '' }); await A.recommend({ task: 't' }); await A.submitFeedback({ tool_id: 1, helpful: 1 });
  out.urls = urls;
  out.norm = { root: ctx2.API.normalize({ success: true, tools: [1] }), nested: ctx2.API.normalize({ success: true, data: { a: 1 } }) };
  console.log(JSON.stringify(out));
})();
"""

    @classmethod
    def setUpClass(cls):
        proc = subprocess.run(["node", "-e", cls.HARNESS, API_JS], capture_output=True, text=True, timeout=60)
        if proc.returncode != 0:
            raise RuntimeError("node harness failed: " + proc.stderr)
        cls.out = json.loads(proc.stdout)

    def test_root_level_response_readable_both_ways(self):
        r = self.out["root"]["ok"]
        self.assertEqual(r["tools"][0]["tool_id"], 1)          # res.tools
        self.assertEqual(r["data"]["tools"][0]["tool_id"], 1)  # res.data.tools
        self.assertEqual(r["count"], 1)

    def test_nested_response_readable_both_ways(self):
        r = self.out["nested"]["ok"]
        self.assertEqual(r["data"]["session_id"], 4)           # res.data.session_id (original shape preserved)
        self.assertEqual(r["session_id"], 4)                   # promoted to root
        self.assertEqual(r["items"], [1, 2])

    def test_nested_array_data_kept_as_is(self):
        self.assertEqual(self.out["nestedList"]["ok"]["data"], [1, 2, 3])

    def test_normalize_does_not_mutate_or_overwrite(self):
        self.assertEqual(self.out["norm"]["root"]["tools"], [1])
        self.assertEqual(self.out["norm"]["nested"]["data"], {"a": 1})

    def test_error_handling(self):
        e = self.out["err404"]["err"]
        self.assertEqual((e["name"], e["status"], e["code"], e["message"]), ("ApiError", 404, "NOT_FOUND", "nope"))
        self.assertEqual(self.out["html500"]["err"]["status"], 500)
        self.assertEqual(self.out["badJson"]["err"]["code"], "BAD_RESPONSE")
        self.assertEqual(self.out["softFail"]["err"]["message"], "soft")

    def test_requests_use_backend_parameter_names(self):
        urls = {(m, u) for m, u in self.out["urls"]}
        self.assertIn(("GET", "/api/compare?ids=1%2C2%2C3"), urls)       # `ids`, not `tools`
        self.assertIn(("DELETE", "/api/saved-tools/7?user_id=5"), urls)
        self.assertIn(("POST", "/api/saved-tools"), urls)
        self.assertIn(("GET", "/api/history?user_id=3&limit=10"), urls)
        self.assertIn(("GET", "/api/tools?search=x%20y"), urls)           # empty params dropped
        self.assertIn(("POST", "/api/recommend"), urls)
        self.assertIn(("POST", "/api/feedback"), urls)


class TestApiJsEndpointsExist(unittest.TestCase):
    """Every `request('METHOD', '/path')` in api.js must map to a real Flask rule."""

    def test_endpoints_in_url_map(self):
        with open(API_JS, encoding="utf-8") as fh:
            src = fh.read()
        calls = re.findall(r"request\('(GET|POST|PUT|DELETE)',\s*'(/[^']*)'", src)
        self.assertGreater(len(calls), 10)
        adapter = app.url_map.bind("localhost")
        for method, path in calls:
            with self.subTest(method=method, path=path):
                concrete = "/api" + path.rstrip("'")
                # dynamic ids appear as '/tools/' + id + '/alternatives' in source; test the static prefix forms
                try:
                    adapter.match(concrete if not concrete.endswith("/") else concrete + "1", method=method)
                except Exception as exc:  # werkzeug NotFound / MethodNotAllowed
                    self.fail(f"{method} {concrete} is not a Flask route: {exc}")


class TestAdminArea(unittest.TestCase):
    """Admin sign-in. Uses throw-away test credentials injected via environment variables."""

    TEST_USER = "qa-admin"
    TEST_PASS = "correct horse battery staple 42"

    @classmethod
    def setUpClass(cls):
        from werkzeug.security import generate_password_hash
        cls._old = {k: os.environ.get(k) for k in ("ADMIN_USERNAME", "ADMIN_PASSWORD_HASH")}
        os.environ["ADMIN_USERNAME"] = cls.TEST_USER
        os.environ["ADMIN_PASSWORD_HASH"] = generate_password_hash(cls.TEST_PASS, method="pbkdf2:sha256:1000")

    @classmethod
    def tearDownClass(cls):
        for k, v in cls._old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def setUp(self):
        from backend import admin_auth
        admin_auth._failures.clear()
        admin_auth._tokens.clear()
        self.client = app.test_client()

    def login(self, user=None, password=None):
        return self.client.post("/api/admin/login", json={"username": user or self.TEST_USER, "password": password or self.TEST_PASS})

    def test_pages_require_login(self):
        res = self.client.get("/admin")
        self.assertEqual(res.status_code, 302)
        self.assertTrue(res.headers["Location"].endswith("/admin/login"))
        self.assertEqual(self.client.get("/admin/login").status_code, 200)

    def test_api_requires_login(self):
        self.assertEqual(self.client.get("/api/admin/overview").status_code, 401)

    def test_wrong_credentials_get_generic_error(self):
        for user, pw in ((self.TEST_USER, "nope"), ("someone-else", self.TEST_PASS)):
            res = self.login(user, pw)
            self.assertEqual(res.status_code, 401)
            self.assertEqual(res.get_json()["error"]["message"], "Invalid username or password.")

    def test_login_overview_logout_flow(self):
        self.assertEqual(self.login().status_code, 200)
        self.assertTrue(self.client.get("/api/admin/session").get_json()["authenticated"])
        self.assertEqual(self.client.get("/admin").status_code, 200)
        res = self.client.get("/api/admin/overview")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()["overview"]
        for key in ("kpis", "users", "feedback", "sessions"):
            self.assertIn(key, data)
        self.assertEqual(res.headers["Cache-Control"], "no-store")
        self.client.post("/api/admin/logout", json={})
        self.assertEqual(self.client.get("/api/admin/overview").status_code, 401)

    def test_forged_session_cookie_is_rejected(self):
        with self.client.session_transaction() as sess:
            sess["admin_token"] = "forged"
            sess["admin"] = True
        self.assertEqual(self.client.get("/api/admin/overview").status_code, 401)

    def test_rate_limit_after_repeated_failures(self):
        for _ in range(5):
            self.assertEqual(self.login(password="bad").status_code, 401)
        res = self.login()          # even the correct password is refused while locked out
        self.assertEqual(res.status_code, 429)
        self.assertIn("Retry-After", res.headers)

    def test_login_validation(self):
        self.assertEqual(self.client.post("/api/admin/login", json={"username": "", "password": ""}).status_code, 400)
        self.assertEqual(self.client.post("/api/admin/login", data="x").status_code, 400)

    def test_real_password_is_not_stored_anywhere_in_the_project(self):
        secret = "Admin" + "@123"       # built at runtime so this file does not contain it
        hits = []
        for base, dirs, files in os.walk(PROJECT_ROOT):
            dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "models", "docs", "notebooks")]
            for name in files:
                if name.endswith((".png", ".pkl", ".db", ".docx", ".pptx", ".ipynb")):
                    continue
                path = os.path.join(base, name)
                try:
                    with open(path, encoding="utf-8") as fh:
                        if secret in fh.read():
                            hits.append(os.path.relpath(path, PROJECT_ROOT))
                except (UnicodeDecodeError, OSError):
                    continue
        self.assertEqual(hits, [])

    def test_login_page_gives_no_hints(self):
        html = self.client.get("/admin/login").get_data(as_text=True).lower()
        for needle in ("placeholder", "value=\"admin", "default password", "hint"):
            self.assertNotIn(needle, html)


class TestThemeAndFooter(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_every_page_has_theme_toggle_and_no_flash_script(self):
        for url in list(PAGES) + ["/admin/login"]:
            with self.subTest(url=url):
                html = self.client.get(url).get_data(as_text=True)
                self.assertIn('id="theme-toggle"', html)
                self.assertIn("airs.theme", html)

    def test_footer_sentence_removed(self):
        for url in PAGES:
            html = self.client.get(url).get_data(as_text=True)
            self.assertNotIn("nothing on screen is hard-coded", html)

    def test_css_defines_light_theme(self):
        res = self.client.get("/static/css/style.css")
        try:
            self.assertIn(':root[data-theme="light"]', res.get_data(as_text=True))
        finally:
            res.close()


if __name__ == "__main__":
    unittest.main()
