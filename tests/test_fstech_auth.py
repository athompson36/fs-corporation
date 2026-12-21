"""Tests for native FS-Tech.io SSO authentication & RBAC enforcement."""
from __future__ import annotations

import http.server
import json
import socketserver
import tempfile
import threading
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from company.core import Company
from company.fstech_auth import FSTECH_COOKIE_NAME, FsTechAuthClient
from company.schema import PAIRING_READ_ONLY_SCOPES
from company.service import create_app


class _MockFsTechServer:
    """In-process mock of fs-tech.io /api/v1/auth/login & /api/v1/corp-demo/verify."""

    def __init__(self) -> None:
        self.users = {
            "andrew": {
                "id": "usr_andrew",
                "username": "andrew",
                "displayName": "Andrew",
                "password": "AdminPassword123!",
                "role": "admin",
                "accountStatus": "active",
                "effectiveRole": "admin",
                "allowed": True,
                "source": "site_admin",
            },
            "viewer": {
                "id": "usr_viewer",
                "username": "viewer",
                "displayName": "Read Only Viewer",
                "password": "ViewerPassword123!",
                "role": "customer",
                "accountStatus": "active",
                "effectiveRole": "read_only",
                "allowed": True,
                "source": "user_override",
            },
            "blocked": {
                "id": "usr_blocked",
                "username": "blocked",
                "displayName": "No Access",
                "password": "BlockedPassword123!",
                "role": "customer",
                "accountStatus": "active",
                "effectiveRole": "none",
                "allowed": False,
                "source": "explicit_required",
            },
        }
        self.tokens: dict[str, str] = {}
        parent = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def _send(self, code: int, body: dict):
                raw = json.dumps(body).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                data = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                if self.path == "/api/v1/auth/login":
                    ident = str(data.get("identifier") or "").strip().lower()
                    pw = str(data.get("password") or "")
                    u = parent.users.get(ident)
                    if not u or u["password"] != pw:
                        return self._send(401, {"error": "Invalid credentials."})
                    tok = f"fstech_sess_{ident}_{len(parent.tokens) + 1}"
                    parent.tokens[tok] = ident
                    return self._send(200, {"token": tok, "user": {"id": u["id"], "username": u["username"]}})

                if self.path == "/api/v1/corp-demo/verify":
                    tok = str(data.get("token") or "").strip()
                    uname = parent.tokens.get(tok)
                    if not uname or uname not in parent.users:
                        return self._send(401, {"authenticated": False, "error": "Invalid session."})
                    u = parent.users[uname]
                    return self._send(
                        200,
                        {
                            "authenticated": True,
                            "user": {
                                "id": u["id"],
                                "username": u["username"],
                                "displayName": u["displayName"],
                                "role": u["role"],
                                "accountStatus": u["accountStatus"],
                            },
                            "access": {
                                "allowed": u["allowed"],
                                "effectiveRole": u["effectiveRole"],
                                "source": u["source"],
                                "label": u["effectiveRole"],
                            },
                        },
                    )

                return self._send(404, {"error": "not found"})

        self._httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
        self.port = self._httpd.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def close(self):
        self._httpd.shutdown()
        self._httpd.server_close()


class FsTechAuthTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self._tmp.name) / "company.db")
        self.company = Company(self.db_path)
        self.company.register_identity("human-ceo", "owner", "local-owner-tok", ["*"])
        self.mock_fstech = _MockFsTechServer()

    def tearDown(self):
        self.mock_fstech.close()
        self.company.close()
        self._tmp.cleanup()

    def test_offline_mode_fails_closed_and_keeps_owner_token(self):
        app = create_app(self.company, fstech_auth=FsTechAuthClient(auth_url=""))
        client = TestClient(app)

        mode = client.get("/api/v1/auth/mode")
        self.assertEqual(mode.status_code, 200)
        self.assertFalse(mode.json()["fstech_auth_enabled"])
        self.assertFalse(mode.json()["authenticated"])

        login_resp = client.post(
            "/api/v1/auth/fstech-login",
            json={"identifier": "andrew", "password": "AdminPassword123!"},
        )
        self.assertEqual(login_resp.status_code, 503)

        # Local owner token still works cleanly
        r = client.get("/api/v1/company", headers={"Authorization": "Bearer local-owner-tok"})
        self.assertEqual(r.status_code, 200)

    def test_admin_login_cookie_grants_full_ceo_desk_rights_without_keys(self):
        auth = FsTechAuthClient(auth_url=self.mock_fstech.url, cache_ttl_sec=0.0)
        app = create_app(self.company, fstech_auth=auth)
        client = TestClient(app)

        # Unauthenticated fails closed
        self.assertEqual(client.get("/api/v1/company").status_code, 401)

        # Sign in with fs-tech.io admin credentials
        res = client.post(
            "/api/v1/auth/fstech-login",
            json={"identifier": "andrew", "password": "AdminPassword123!"},
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["access_level"], "admin")
        self.assertEqual(body["scopes"], ["*"])
        self.assertEqual(body["user"]["username"], "andrew")
        self.assertIn(FSTECH_COOKIE_NAME, res.cookies)

        # Auth mode now confirms authenticated via fs-tech.io cookie
        mode = client.get("/api/v1/auth/mode").json()
        self.assertTrue(mode["fstech_auth_enabled"])
        self.assertTrue(mode["authenticated"])
        self.assertEqual(mode["auth_provider"], "fs-tech.io")
        self.assertEqual(mode["access_level"], "admin")

        # Full CEO actions work purely via HttpOnly cookie — zero owner token pasted!
        sess = client.get("/api/v1/session")
        self.assertEqual(sess.status_code, 200)
        self.assertEqual(sess.json()["scopes"], ["*"])

        pause = client.post("/api/v1/company/pause", json={"payload": {}})
        self.assertEqual(pause.status_code, 200)
        resume = client.post("/api/v1/company/resume", json={"payload": {}})
        self.assertEqual(resume.status_code, 200)

        # Finance & Org CEO-only operations succeed
        fin = client.get("/api/v1/finance/summary")
        self.assertEqual(fin.status_code, 200)
        dept = client.post(
            "/api/v1/org/departments",
            json={
                "payload": {
                    "id": "fstech-lab",
                    "name": "FS-Tech Lab",
                    "head_title": "Lab Director",
                    "mission": "Live Demo R&D",
                    "room_type": "workspace",
                }
            },
        )
        self.assertEqual(dept.status_code, 200)

        # Sign out clears cookie and immediately locks API again
        out = client.post("/api/v1/auth/fstech-logout")
        self.assertEqual(out.status_code, 200)
        self.assertEqual(client.get("/api/v1/company").status_code, 401)

    def test_readonly_user_can_explore_but_is_hard_blocked_from_all_writes(self):
        auth = FsTechAuthClient(auth_url=self.mock_fstech.url, cache_ttl_sec=0.0)
        app = create_app(self.company, fstech_auth=auth)
        client = TestClient(app)

        res = client.post(
            "/api/v1/auth/fstech-login",
            json={"identifier": "viewer", "password": "ViewerPassword123!"},
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["access_level"], "read_only")
        self.assertEqual(res.json()["scopes"], list(PAIRING_READ_ONLY_SCOPES))

        # Reads succeed
        self.assertEqual(client.get("/api/v1/company").status_code, 200)
        self.assertEqual(client.get("/api/v1/headquarters").status_code, 200)

        # Every mutating method is hard-blocked (403)
        self.assertEqual(
            client.post("/api/v1/company/pause", json={"payload": {}}).status_code,
            403,
        )
        self.assertEqual(
            client.patch("/api/v1/settings", json={"payload": {"changes": {}}}).status_code,
            403,
        )
        self.assertEqual(
            client.post("/api/v1/employees", json={"payload": {}}).status_code,
            403,
        )

    def test_unassigned_or_revoked_user_and_unreachable_auth_fail_closed(self):
        auth = FsTechAuthClient(auth_url=self.mock_fstech.url, cache_ttl_sec=0.0)
        app = create_app(self.company, fstech_auth=auth)
        client = TestClient(app)

        # Wrong password -> 401
        bad_pw = client.post(
            "/api/v1/auth/fstech-login",
            json={"identifier": "andrew", "password": "wrong"},
        )
        self.assertEqual(bad_pw.status_code, 401)

        # Valid fs-tech.io user without demo role -> 403
        no_access = client.post(
            "/api/v1/auth/fstech-login",
            json={"identifier": "blocked", "password": "BlockedPassword123!"},
        )
        self.assertEqual(no_access.status_code, 403)

        # Live demotion & revocation take effect immediately
        res = client.post(
            "/api/v1/auth/fstech-login",
            json={"identifier": "andrew", "password": "AdminPassword123!"},
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(client.post("/api/v1/company/pause", json={"payload": {}}).status_code, 200)

        # Demote to read_only -> immediate 403 on write
        self.mock_fstech.users["andrew"]["effectiveRole"] = "read_only"
        self.assertEqual(client.post("/api/v1/company/resume", json={"payload": {}}).status_code, 403)

        # Revoke to none -> immediate 403 on read
        self.mock_fstech.users["andrew"]["allowed"] = False
        self.mock_fstech.users["andrew"]["effectiveRole"] = "none"
        self.assertEqual(client.get("/api/v1/company").status_code, 403)

        # Unreachable fs-tech.io server fails closed
        dead_auth = FsTechAuthClient(auth_url="http://127.0.0.1:1", timeout_sec=0.5)
        dead_client = TestClient(create_app(self.company, fstech_auth=dead_auth))
        self.assertEqual(
            dead_client.post(
                "/api/v1/auth/fstech-login",
                json={"identifier": "andrew", "password": "AdminPassword123!"},
            ).status_code,
            503,
        )


if __name__ == "__main__":
    unittest.main()
