"""Tests for native local desktop zero-sign-in loopback session auth and its security boundaries."""
from __future__ import annotations

import http.cookiejar
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from fastapi.testclient import TestClient

from company.api_manager_app import ApiManagerBackend
from company.core import Company
from company.desktop_launcher import ManagedServer, select_port
from company.fstech_auth import FsTechAuthClient
from company.local_secrets import set_local_secret
from company.service import DESKTOP_COOKIE_NAME, create_app


class DesktopLocalAuthTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self._tmp.name) / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.old_data_dir = os.environ.get("FS_CORP_DATA_DIR")
        self.old_gemini = os.environ.get("GEMINI_API_KEY")
        os.environ["FS_CORP_DATA_DIR"] = str(self.data_dir)
        os.environ.pop("GEMINI_API_KEY", None)
        self.db_path = str(self.data_dir / "company.db")
        self.company = Company(self.db_path)
        self.owner_token = "owner-secret-token-never-in-cookie"
        self.company.register_identity("human-ceo", "owner", self.owner_token, ["*"])
        self.company.bootstrap_starter_workspace("human-ceo")

    def tearDown(self):
        self.company.close()
        if self.old_data_dir is None:
            os.environ.pop("FS_CORP_DATA_DIR", None)
        else:
            os.environ["FS_CORP_DATA_DIR"] = self.old_data_dir
        if self.old_gemini is None:
            os.environ.pop("GEMINI_API_KEY", None)
        else:
            os.environ["GEMINI_API_KEY"] = self.old_gemini
        self._tmp.cleanup()

    def test_desktop_mode_authenticates_loopback_desk_without_sign_in_and_detects_api_manager_key(self):
        app = create_app(
            self.company,
            fstech_auth=FsTechAuthClient(auth_url=""),
            desktop_mode=True,
        )
        client = TestClient(app)

        # 1. Raw unauthenticated API calls still fail closed before visiting /desk
        self.assertEqual(client.get("/api/v1/company").status_code, 401)
        self.assertEqual(client.get("/api/v1/company/api-connection").status_code, 401)

        # 2. Visiting /desk in native desktop mode sets an HttpOnly SameSite=Strict cookie (never containing owner_token)
        desk_res = client.get("/desk")
        self.assertEqual(desk_res.status_code, 200)
        set_cookie = desk_res.headers.get("set-cookie", "")
        self.assertIn(f"{DESKTOP_COOKIE_NAME}=", set_cookie)
        self.assertIn("HttpOnly", set_cookie)
        self.assertIn("SameSite=strict", set_cookie.lower().replace("samesite=strict", "SameSite=strict"))
        self.assertNotIn(self.owner_token, set_cookie)
        self.assertNotIn(self.owner_token, desk_res.text)

        # 3. /api/v1/auth/mode reports authenticated via local-desktop without any Bearer header
        mode = client.get("/api/v1/auth/mode")
        self.assertEqual(mode.status_code, 200)
        mj = mode.json()
        self.assertTrue(mj["authenticated"])
        self.assertTrue(mj["desktop_mode"])
        self.assertFalse(mj["fstech_auth_enabled"])
        self.assertEqual(mj["auth_provider"], "local-desktop")
        self.assertEqual(mj["access_level"], "admin")
        self.assertIn("*", mj["scopes"])

        # 4. API key added in API Manager (secrets.env) is immediately detected without sign-in or token paste
        set_local_secret(self.data_dir, "GEMINI_API_KEY", "AIzaSyDesktopTestKey12345")
        conn = client.get("/api/v1/company/api-connection")
        self.assertEqual(conn.status_code, 200, conn.text)
        cj = conn.json()
        self.assertTrue(cj["connected"])
        self.assertIn("gemini", cj["providers"])

        # 5. Stale/invalid Bearer token in Authorization header does not break local desktop cookie auth
        stale_res = client.get(
            "/api/v1/company/api-connection",
            headers={"Authorization": "Bearer stale-token-from-old-install"},
        )
        self.assertEqual(stale_res.status_code, 200)
        self.assertTrue(stale_res.json()["connected"])

        # 6. Same-origin mutating requests work cleanly with desktop cookie
        auto_assign = client.post(
            "/api/v1/model-routing/auto-assign",
            json={"payload": {}},
            headers={"Idempotency-Key": "desktop-auto-assign-1", "Origin": "http://testserver"},
        )
        self.assertEqual(auto_assign.status_code, 200, auto_assign.text)

    def test_desktop_mode_enforces_csrf_proxy_and_rotation_boundaries(self):
        app = create_app(
            self.company,
            fstech_auth=FsTechAuthClient(auth_url=""),
            desktop_mode=True,
        )
        client = TestClient(app)

        # Reverse proxy headers must fail closed (never mint desktop cookie behind proxy)
        proxied = client.get("/desk", headers={"X-Forwarded-For": "203.0.113.10"})
        self.assertEqual(proxied.status_code, 200)
        self.assertNotIn(DESKTOP_COOKIE_NAME, proxied.headers.get("set-cookie", ""))
        self.assertEqual(client.get("/api/v1/company").status_code, 401)

        # Obtain valid loopback desktop cookie
        self.assertEqual(client.get("/desk").status_code, 200)
        self.assertEqual(client.get("/api/v1/company").status_code, 200)

        # Cross-site mutation with Sec-Fetch-Site: cross-site is denied 403
        bad_sfs = client.post(
            "/api/v1/model-routing/auto-assign",
            json={"payload": {}},
            headers={"Idempotency-Key": "csrf-1", "Sec-Fetch-Site": "cross-site"},
        )
        self.assertEqual(bad_sfs.status_code, 403)

        # Cross-origin mutation with evil Origin is denied 403
        bad_orig = client.post(
            "/api/v1/model-routing/auto-assign",
            json={"payload": {}},
            headers={"Idempotency-Key": "csrf-2", "Origin": "https://evil.example"},
        )
        self.assertEqual(bad_orig.status_code, 403)

        # Rotating owner token immediately invalidates existing desktop cookie
        self.company.rotate_owner_token(self.owner_token, "brand-new-owner-token")
        self.assertEqual(client.get("/api/v1/company").status_code, 401)

    def test_non_desktop_and_fstech_modes_never_issue_desktop_cookie(self):
        # Default (desktop_mode=False) never mints desktop cookie
        app_default = create_app(self.company, fstech_auth=FsTechAuthClient(auth_url=""))
        c1 = TestClient(app_default)
        r1 = c1.get("/desk")
        self.assertNotIn(DESKTOP_COOKIE_NAME, r1.headers.get("set-cookie", ""))
        self.assertEqual(c1.get("/api/v1/company").status_code, 401)
        self.assertFalse(c1.get("/api/v1/auth/mode").json()["desktop_mode"])

        # Even if desktop_mode=True, enabling fs-tech.io auth disables local desktop auto-session
        app_hosted = create_app(
            self.company,
            fstech_auth=FsTechAuthClient(auth_url="http://127.0.0.1:9"),
            desktop_mode=True,
        )
        c2 = TestClient(app_hosted)
        r2 = c2.get("/desk")
        self.assertNotIn(DESKTOP_COOKIE_NAME, r2.headers.get("set-cookie", ""))
        self.assertEqual(c2.get("/api/v1/company").status_code, 401)
        self.assertFalse(c2.get("/api/v1/auth/mode").json()["desktop_mode"])

    def test_managed_desktop_server_with_api_manager_works_end_to_end_without_sign_in(self):
        port, reused = select_port("127.0.0.1", 18891)
        self.assertFalse(reused)
        with tempfile.TemporaryDirectory() as td:
            dd = Path(td) / "desktop-data"
            srv = ManagedServer(host="127.0.0.1", port=port, data_dir=dd)
            try:
                health = srv.start(timeout=15.0)
                self.assertTrue(health["ok"])

                # Simulate user adding Gemini API key in native API Manager app
                mgr = ApiManagerBackend(data_dir=dd, base_url=f"http://127.0.0.1:{port}")
                try:
                    mgr.save_api_key("GEMINI_API_KEY", "AIzaSyLiveManagedServerTestKey")
                finally:
                    mgr.close()

                # Simulate user's browser opening http://127.0.0.1:<port>/desk with zero stored tokens
                jar = http.cookiejar.CookieJar()
                opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

                # Raw API call without visiting /desk still returns 401
                with self.assertRaises(urllib.error.HTTPError) as exc_ctx:
                    opener.open(f"http://127.0.0.1:{port}/api/v1/company/api-connection", timeout=5)
                self.assertEqual(exc_ctx.exception.code, 401)

                # Open /desk -> receives HttpOnly desktop session cookie
                with opener.open(f"http://127.0.0.1:{port}/desk", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                cookie_names = {c.name for c in jar}
                self.assertIn(DESKTOP_COOKIE_NAME, cookie_names)

                # CEO Desk immediately sees the API Manager key with ZERO sign-in!
                with opener.open(f"http://127.0.0.1:{port}/api/v1/company/api-connection", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    body = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(body["connected"])
                    self.assertIn("gemini", body["providers"])
            finally:
                srv.stop()


if __name__ == "__main__":
    unittest.main()
