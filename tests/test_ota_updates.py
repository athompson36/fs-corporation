"""Comprehensive unit & integration tests for Over-The-Air (OTA) Updates (ADR-091)."""
from __future__ import annotations

import hashlib
import http.server
import json
import os
import socketserver
import sqlite3
import stat
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from company import __version__, ota
from company.core import Company
from company.desktop_launcher import main as launcher_main
from company.service import create_app


class _MockFsTechOtaServer:
    """Loopback mock of fs-tech.io OTA manifest, device-code auth, login, and download vault."""

    def __init__(self, *, version: str = "9.9.9", pkg_bytes: bytes = b"FAKE-MACOS-PKG-BINARY-PAYLOAD-v9.9.9"):
        self.version = version
        self.pkg_bytes = pkg_bytes
        self.pkg_sha256 = hashlib.sha256(pkg_bytes).hexdigest()
        self.corrupt_download = False
        self.redirect_download_to: str | None = None
        self.device_approved = False
        self.valid_token = "fstech_mock_ota_session_token_999"
        self.received_auth_headers: list[str] = []
        self._httpd: socketserver.TCPServer | None = None
        self._thread: threading.Thread | None = None
        self.base_url = ""

    def __enter__(self) -> "_MockFsTechOtaServer":
        srv = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):  # pragma: no cover
                return

            def _send_json(self, code: int, body: dict):
                raw = json.dumps(body).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                path = self.path.split("?", 1)[0]
                if path == "/api/v1/updates/fs-corporation/latest.json":
                    manifest = {
                        "product": "FS-Corporation",
                        "productId": "fs-corporation",
                        "version": srv.version,
                        "channel": "beta",
                        "pubDate": "2026-12-23T05:00:00Z",
                        "releaseUrl": f"{srv.base_url}/account?tab=downloads",
                        "requiresAuth": True,
                        "authEndpoints": {
                            "deviceStart": f"{srv.base_url}/api/v1/auth/device/start",
                            "devicePoll": f"{srv.base_url}/api/v1/auth/device/poll",
                            "login": f"{srv.base_url}/api/v1/auth/login",
                            "me": f"{srv.base_url}/api/v1/auth/me",
                        },
                        "releaseNotes": f"FS-Corporation {srv.version} test OTA release with SHA-256 integrity verification.",
                        "available": True,
                        "platforms": {
                            "macos-aarch64-pkg": {
                                "id": "corp-macos-pkg",
                                "artifactId": "corp-macos-pkg",
                                "fileName": f"FS-Corporation-{srv.version}-macOS-arm64.pkg",
                                "url": f"{srv.base_url}/api/v1/store/downloads/fs-corporation/corp-macos-pkg",
                                "sha256": srv.pkg_sha256,
                                "sizeBytes": len(srv.pkg_bytes),
                                "sizeLabel": "1.0 KB",
                                "platform": "macOS",
                                "arch": "arm64 · Signed Installer Package",
                                "requiresAuth": True,
                            },
                            "windows-x64-portable": {
                                "id": "corp-windows-setup",
                                "artifactId": "corp-windows-setup",
                                "fileName": f"FS-Corporation-{srv.version}-Windows-x64-Setup.exe",
                                "url": f"{srv.base_url}/api/v1/store/downloads/fs-corporation/corp-windows-setup",
                                "sha256": srv.pkg_sha256,
                                "sizeBytes": len(srv.pkg_bytes),
                                "sizeLabel": "1.0 KB",
                                "platform": "Windows",
                                "arch": "x64 · FS-Corporation + API Manager",
                                "requiresAuth": True,
                            },
                        },
                    }
                    self._send_json(200, manifest)
                    return

                if path.startswith("/api/v1/store/downloads/fs-corporation/"):
                    auth = self.headers.get("Authorization") or ""
                    srv.received_auth_headers.append(auth)
                    if srv.redirect_download_to:
                        self.send_response(302)
                        self.send_header("Location", srv.redirect_download_to)
                        self.end_headers()
                        return
                    if auth != f"Bearer {srv.valid_token}":
                        self._send_json(401, {"error": "FS-Tech sign-in required for Vault download."})
                        return
                    payload = b"CORRUPTED-BYTES!!" if srv.corrupt_download else srv.pkg_bytes
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", str(len(payload)))
                    self.send_header("X-Checksum-SHA256", srv.pkg_sha256)
                    self.end_headers()
                    self.wfile.write(payload)
                    return

                self._send_json(404, {"error": "not found"})

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(length) if length > 0 else b"{}"
                body = json.loads(raw.decode("utf-8") or "{}")
                path = self.path.split("?", 1)[0]
                if path == "/api/v1/auth/device/start":
                    self._send_json(201, {
                        "deviceCode": "dev_test_001",
                        "userCode": "CORP-9999",
                        "verificationPath": "/account?deviceCode=CORP-9999",
                        "expiresInSeconds": 900,
                        "pollIntervalSeconds": 2,
                    })
                    return
                if path == "/api/v1/auth/device/poll":
                    if body.get("deviceCode") != "dev_test_001":
                        self._send_json(404, {"status": "invalid"})
                        return
                    if not srv.device_approved:
                        self._send_json(202, {"status": "authorization_pending"})
                        return
                    self._send_json(200, {
                        "status": "approved",
                        "token": srv.valid_token,
                        "expiresAt": "2099-01-01T00:00:00Z",
                        "user": {
                            "id": "u-andrew",
                            "username": "andrew",
                            "email": "andrew@fs-tech.io",
                            "role": "admin",
                            "betaStatus": "active",
                        },
                    })
                    return
                if path == "/api/v1/auth/login":
                    if body.get("identifier") == "andrew@fs-tech.io" and body.get("password") == "secret-pw":
                        self._send_json(200, {
                            "token": srv.valid_token,
                            "expiresAt": "2099-01-01T00:00:00Z",
                            "user": {"username": "andrew", "email": "andrew@fs-tech.io", "role": "admin"},
                        })
                    else:
                        self._send_json(401, {"error": "Invalid credentials."})
                    return
                self._send_json(404, {"error": "not found"})

        http.server.ThreadingHTTPServer.allow_reuse_address = True
        self._httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = self._httpd.server_address[1]
        self.base_url = f"http://127.0.0.1:{port}"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *args):
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()


class OtaUpdatesTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self._tmp.name)
        self.db_path = self.data_dir / "company.db"
        self.company = Company(str(self.db_path))
        self.token = "owner-ota-test-token"
        self.company.register_identity("human-ceo", "owner", self.token, ["*"])
        self.company.bootstrap_starter_workspace("human-ceo")
        self.auth_headers = {"Authorization": f"Bearer {self.token}"}

    def tearDown(self):
        self.company.close()
        self._tmp.cleanup()

    def test_semver_comparison_url_security_and_platform_selection(self):
        self.assertTrue(ota.is_newer_version("0.4.2", "0.4.1"))
        self.assertTrue(ota.is_newer_version("0.10.0", "0.4.9"))
        self.assertTrue(ota.is_newer_version("1.0.0", "1.0.0-beta.2"))
        self.assertTrue(ota.is_newer_version("1.0.0-beta.2", "1.0.0-beta.1"))
        self.assertFalse(ota.is_newer_version("v0.4.2", "0.4.2"))
        self.assertFalse(ota.is_newer_version("0.4.1", "0.4.2"))

        # URL security: HTTPS allowed; loopback HTTP allowed; remote HTTP & embedded creds rejected
        self.assertEqual(
            ota.validate_ota_url("https://fs-tech.io/api/v1/updates/fs-corporation/latest.json"),
            "https://fs-tech.io/api/v1/updates/fs-corporation/latest.json",
        )
        self.assertEqual(
            ota.validate_ota_url("http://127.0.0.1:9999/latest.json"),
            "http://127.0.0.1:9999/latest.json",
        )
        with self.assertRaises(ota.OtaError):
            ota.validate_ota_url("http://evil.example.com/latest.json")
        with self.assertRaises(ota.OtaError):
            ota.validate_ota_url("https://user:pass@fs-tech.io/latest.json")
        with self.assertRaises(ota.OtaError):
            ota.validate_same_origin(
                "https://evil.example.com/pkg.dmg",
                "https://fs-tech.io/api/v1/updates/fs-corporation/latest.json",
            )

        # Platform selection
        sample_artifacts = [
            {"id": "corp-macos-pkg", "platform_key": "macos-aarch64-pkg", "file_name": "a.pkg", "platform": "macOS"},
            {"id": "corp-windows-setup", "platform_key": "windows-x64-portable", "file_name": "a.exe", "platform": "Windows"},
            {"id": "corp-control-plane", "platform_key": "corp-control-plane", "file_name": "a.zip", "platform": "Linux"},
        ]
        self.assertEqual(ota.select_artifact(sample_artifacts, sys_platform="darwin")["id"], "corp-macos-pkg")
        self.assertEqual(ota.select_artifact(sample_artifacts, sys_platform="win32")["id"], "corp-windows-setup")
        self.assertEqual(ota.select_artifact(sample_artifacts, sys_platform="linux")["id"], "corp-control-plane")

    def test_full_desktop_ota_lifecycle_device_auth_download_verify_backup_and_apply(self):
        with _MockFsTechOtaServer(version="9.9.9") as mock_srv:
            manifest_url = f"{mock_srv.base_url}/api/v1/updates/fs-corporation/latest.json"
            self.company.patch_company_settings("human-ceo", {"FS_CORP_OTA_MANIFEST_URL": manifest_url})

            app = create_app(self.company, desktop_mode=True)
            client = TestClient(app)

            # 1. Initial status
            st0 = client.get("/api/v1/ota/status", headers=self.auth_headers)
            self.assertEqual(st0.status_code, 200)
            body0 = st0.json()
            self.assertEqual(body0["current_version"], __version__)
            self.assertTrue(body0["install_allowed"])
            self.assertFalse(body0["auth"]["authenticated"])

            # 2. Check for updates (public, zero auth needed)
            chk = client.post("/api/v1/ota/check", headers=self.auth_headers, json={"payload": {}})
            self.assertEqual(chk.status_code, 200)
            chk_body = chk.json()
            self.assertTrue(chk_body["update_available"])
            self.assertEqual(chk_body["latest_version"], "9.9.9")
            self.assertGreaterEqual(len(chk_body["artifacts"]), 2)

            # 3. Downloading without Vault auth fails closed 401
            dl_unauth = client.post(
                "/api/v1/ota/download",
                headers={**self.auth_headers, "Idempotency-Key": "ota-dl-unauth-1"},
                json={"payload": {"artifact_id": "corp-macos-pkg"}},
            )
            self.assertEqual(dl_unauth.status_code, 401)

            # 4. Device-code pairing flow
            dev_start = client.post(
                "/api/v1/ota/auth/device/start",
                headers=self.auth_headers,
                json={"payload": {}},
            )
            self.assertEqual(dev_start.status_code, 200)
            start_body = dev_start.json()
            self.assertEqual(start_body["user_code"], "CORP-9999")
            self.assertIn("deviceCode=CORP-9999", start_body["verification_url"])

            # Poll while pending -> authorization_pending
            poll1 = client.post(
                "/api/v1/ota/auth/device/poll",
                headers=self.auth_headers,
                json={"payload": {"device_code": start_body["device_code"]}},
            )
            self.assertEqual(poll1.status_code, 200)
            self.assertEqual(poll1.json()["status"], "authorization_pending")

            # Approve on fs-tech.io -> poll stores token in 0600 ota-auth.json and NEVER leaks raw token
            mock_srv.device_approved = True
            poll2 = client.post(
                "/api/v1/ota/auth/device/poll",
                headers=self.auth_headers,
                json={"payload": {"device_code": start_body["device_code"]}},
            )
            self.assertEqual(poll2.status_code, 200)
            poll2_body = poll2.json()
            self.assertEqual(poll2_body["status"], "approved")
            self.assertTrue(poll2_body["authenticated"])
            self.assertEqual(poll2_body["user"]["email"], "andrew@fs-tech.io")
            self.assertNotIn(mock_srv.valid_token, json.dumps(poll2_body))

            auth_file = self.data_dir / "ota" / "ota-auth.json"
            self.assertTrue(auth_file.is_file())
            if os.name != "nt":
                self.assertEqual(stat.S_IMODE(auth_file.stat().st_mode), 0o600)

            # 5. Verified download (with idempotency key)
            dl_ok = client.post(
                "/api/v1/ota/download",
                headers={**self.auth_headers, "Idempotency-Key": "ota-dl-ok-1"},
                json={"payload": {"artifact_id": "corp-macos-pkg"}},
            )
            self.assertEqual(dl_ok.status_code, 200)
            dl_res = dl_ok.json()["result"]
            self.assertEqual(dl_res["sha256"], mock_srv.pkg_sha256)
            self.assertEqual(dl_res["size_bytes"], len(mock_srv.pkg_bytes))
            self.assertTrue(Path(dl_res["path"]).is_file())

            # 6. Apply (dry_run=True): TOCTOU re-verify + automatic SQLite backup + audit event
            ap = client.post(
                "/api/v1/ota/apply",
                headers={**self.auth_headers, "Idempotency-Key": "ota-apply-ok-1"},
                json={"payload": {"artifact_id": "corp-macos-pkg", "dry_run": True}},
            )
            self.assertEqual(ap.status_code, 200)
            ap_res = ap.json()["result"]
            self.assertTrue(ap_res["ok"])
            self.assertEqual(ap_res["sha256"], mock_srv.pkg_sha256)
            self.assertTrue(ap_res["dry_run"])
            backup_path = Path(ap_res["backup_path"])
            self.assertTrue(backup_path.is_file())
            # Confirm SQLite backup is valid and readable
            bconn = sqlite3.connect(str(backup_path))
            try:
                cnt = bconn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
                self.assertGreater(cnt, 0)
            finally:
                bconn.close()

            # Confirm append-only audit events recorded
            ev_types = [
                r[0]
                for r in self.company.db.execute(
                    "SELECT kind FROM events WHERE kind LIKE 'ota.%'"
                ).fetchall()
            ]
            self.assertIn("ota.checked", ev_types)
            self.assertIn("ota.downloaded", ev_types)
            self.assertIn("ota.applied", ev_types)

    def test_ota_tampered_sha256_redirect_toctou_and_zip_slip_fail_closed(self):
        with _MockFsTechOtaServer(version="9.9.9") as mock_srv:
            manifest_url = f"{mock_srv.base_url}/api/v1/updates/fs-corporation/latest.json"
            self.company.patch_company_settings("human-ceo", {"FS_CORP_OTA_MANIFEST_URL": manifest_url})
            app = create_app(self.company, desktop_mode=True)
            client = TestClient(app)

            # Direct login
            bad_login = client.post(
                "/api/v1/ota/auth/login",
                headers=self.auth_headers,
                json={"payload": {"identifier": "andrew@fs-tech.io", "password": "wrong"}},
            )
            self.assertEqual(bad_login.status_code, 401)
            ok_login = client.post(
                "/api/v1/ota/auth/login",
                headers=self.auth_headers,
                json={"payload": {"identifier": "andrew@fs-tech.io", "password": "secret-pw"}},
            )
            self.assertEqual(ok_login.status_code, 200)
            self.assertTrue(ok_login.json()["authenticated"])
            self.assertNotIn(mock_srv.valid_token, ok_login.text)

            # 1. Corrupted download bytes fail SHA-256 verification and clean up .part
            mock_srv.corrupt_download = True
            bad_dl = client.post(
                "/api/v1/ota/download",
                headers={**self.auth_headers, "Idempotency-Key": "ota-dl-bad-sha"},
                json={"payload": {"artifact_id": "corp-macos-pkg"}},
            )
            self.assertEqual(bad_dl.status_code, 422)
            dl_dir = self.data_dir / "ota" / "downloads"
            self.assertEqual(list(dl_dir.glob("*")), [])
            mock_srv.corrupt_download = False

            # 2. Unexpected HTTP 302 redirect fails closed without following
            mock_srv.redirect_download_to = "https://evil.example.com/steal"
            redir_dl = client.post(
                "/api/v1/ota/download",
                headers={**self.auth_headers, "Idempotency-Key": "ota-dl-redir"},
                json={"payload": {"artifact_id": "corp-macos-pkg"}},
            )
            self.assertEqual(redir_dl.status_code, 422)
            self.assertIn("redirect", redir_dl.json()["detail"].lower())
            mock_srv.redirect_download_to = None

            # 3. Clean download followed by disk tampering -> TOCTOU apply rejects 422 and deletes file
            good_dl = client.post(
                "/api/v1/ota/download",
                headers={**self.auth_headers, "Idempotency-Key": "ota-dl-good"},
                json={"payload": {"artifact_id": "corp-macos-pkg"}},
            )
            self.assertEqual(good_dl.status_code, 200)
            staged_path = Path(good_dl.json()["result"]["path"])
            staged_path.write_bytes(b"TAMPERED-AFTER-DOWNLOAD")

            bad_apply = client.post(
                "/api/v1/ota/apply",
                headers={**self.auth_headers, "Idempotency-Key": "ota-apply-toctou"},
                json={"payload": {"artifact_id": "corp-macos-pkg", "dry_run": True}},
            )
            self.assertEqual(bad_apply.status_code, 422)
            self.assertFalse(staged_path.exists())

            # 4. Zip-Slip protection rejects escaping archive paths
            evil_zip = self.data_dir / "evil.zip"
            with zipfile.ZipFile(evil_zip, "w") as zf:
                zf.writestr("../../escaped.txt", "boom")
            with self.assertRaises(ota.OtaIntegrityError):
                ota._safe_extract_zip(evil_zip, self.data_dir / "extract_target")

            # 5. Disconnect auth removes token file cleanly
            disc = client.delete("/api/v1/ota/auth", headers=self.auth_headers)
            self.assertEqual(disc.status_code, 200)
            self.assertFalse(disc.json()["authenticated"])
            self.assertFalse((self.data_dir / "ota" / "ota-auth.json").exists())

    def test_hosted_mode_allows_check_but_blocks_download_auth_and_apply_403_and_cli_check(self):
        with _MockFsTechOtaServer(version="9.9.9") as mock_srv:
            manifest_url = f"{mock_srv.base_url}/api/v1/updates/fs-corporation/latest.json"
            self.company.patch_company_settings("human-ceo", {"FS_CORP_OTA_MANIFEST_URL": manifest_url})

            # Hosted container mode (desktop_mode=False)
            app_hosted = create_app(self.company, desktop_mode=False)
            client = TestClient(app_hosted)

            st = client.get("/api/v1/ota/status", headers=self.auth_headers)
            self.assertEqual(st.status_code, 200)
            self.assertFalse(st.json()["desktop_mode"])
            self.assertFalse(st.json()["install_allowed"])

            # Check works read-only on hosted deployments
            chk = client.post("/api/v1/ota/check", headers=self.auth_headers, json={"payload": {}})
            self.assertEqual(chk.status_code, 200)
            self.assertTrue(chk.json()["update_available"])

            # Auth, Download, and Apply MUST fail closed 403 on hosted servers
            self.assertEqual(
                client.post("/api/v1/ota/auth/device/start", headers=self.auth_headers, json={"payload": {}}).status_code,
                403,
            )
            self.assertEqual(
                client.post(
                    "/api/v1/ota/auth/login",
                    headers=self.auth_headers,
                    json={"payload": {"identifier": "a", "password": "b"}},
                ).status_code,
                403,
            )
            self.assertEqual(
                client.post(
                    "/api/v1/ota/download",
                    headers={**self.auth_headers, "Idempotency-Key": "hosted-dl"},
                    json={"payload": {}},
                ).status_code,
                403,
            )
            self.assertEqual(
                client.post(
                    "/api/v1/ota/apply",
                    headers={**self.auth_headers, "Idempotency-Key": "hosted-apply"},
                    json={"payload": {"dry_run": True}},
                ).status_code,
                403,
            )

            # CLI `fs-corporation update check` works end-to-end
            rc = launcher_main(["update", "check", "--data-dir", str(self.data_dir), "--manifest-url", manifest_url])
            self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
