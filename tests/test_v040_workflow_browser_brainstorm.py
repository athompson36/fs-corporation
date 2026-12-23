"""Tests for v0.4.0: Wizard dependency fulfillment & worker kickoff, local drive browser,
GitHub PAT private repo inspection, collaborative brainstorming meetings, and
editable Meeting Summary Sidebar / Pending Decisions one-click approval.
"""
from __future__ import annotations

import base64
import http.server
import json
import os
import socketserver
import tempfile
import threading
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from company import github_pat
from company.api_manager_app import ApiManagerBackend
from company.core import Company
from company.fstech_auth import FsTechAuthClient
from company.local_secrets import set_local_secret
from company.service import create_app


class _MockGeminiServer:
    def __init__(self):
        self.calls = []
        self.next_text = None
        parent = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                parent.calls.append({"path": self.path, "body": body})
                text = parent.next_text
                if callable(text):
                    text = text(body)
                if not text:
                    prompt = json.dumps(body)
                    if "Synthesize this CEO & team brainstorming meeting" in prompt:
                        text = json.dumps({
                            "title": "Pulse Analytics Dashboard",
                            "brief": "Build a local-first analytics dashboard with live telemetry and independent QC verification.",
                            "domain": "software",
                            "acceptance_criteria": "All unit tests pass and independent QC approves deliverables.",
                            "due_days": 7,
                            "summary_bullets": [
                                "Use lightweight SQLite event projections with zero invented metrics.",
                                "Engineering leads API & UI while Product validates UX and Quality audits diffs.",
                            ],
                            "department_budgets": {"engineering": 600, "product": 300, "quality": 200},
                            "tasks": [
                                {"key": "task-1", "department_id": "engineering", "title": "Build telemetry API & UI", "brief": "Implement analytics endpoints and dashboard.", "depends_on": []},
                                {"key": "task-2", "department_id": "product", "title": "Define UX acceptance checklist", "brief": "Document user stories and metrics.", "depends_on": []},
                                {"key": "task-3", "department_id": "quality", "title": "Independent QC audit", "brief": "Inspect deliverables against criteria.", "depends_on": ["task-1"]},
                            ],
                        })
                    else:
                        text = (
                            "Building on the CEO's direction and our team charter, I recommend a clean vertical slice "
                            "starting with deterministic SQLite projections, strict test coverage, and a $6.00 engineering "
                            "budget paired with independent QC sign-off."
                        )
                payload = json.dumps({
                    "candidates": [{"content": {"parts": [{"text": text}]}}],
                    "usageMetadata": {"promptTokenCount": 40, "candidatesTokenCount": 60, "totalTokenCount": 100},
                }).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        self._httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._httpd.server_address[1]}"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def close(self):
        self._httpd.shutdown()
        self._httpd.server_close()


class _MockGitHubPatServer:
    def __init__(self):
        self.requests = []
        parent = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                return

            def _send(self, code, data, headers=None):
                raw = json.dumps(data).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                auth = self.headers.get("Authorization") or ""
                parent.requests.append((self.path, auth))
                if auth != "Bearer ghp_valid_private_token":
                    return self._send(401, {"message": "Bad credentials"})
                path_only = self.path.split("?", 1)[0]
                if path_only == "/user":
                    return self._send(
                        200,
                        {"login": "andrew", "name": "Andrew", "total_private_repos": 3, "public_repos": 2},
                        {"X-OAuth-Scopes": "repo, read:user"},
                    )
                if path_only == "/user/repos":
                    return self._send(200, [
                        {
                            "id": 9001,
                            "full_name": "andrew/private-core",
                            "name": "private-core",
                            "private": True,
                            "default_branch": "main",
                            "description": "Private core service",
                            "language": "Python",
                            "html_url": "https://github.com/andrew/private-core",
                            "updated_at": "2026-12-22T00:00:00Z",
                            "permissions": {"pull": True, "push": False},
                        },
                        {
                            "id": 9002,
                            "full_name": "andrew/public-cli",
                            "name": "public-cli",
                            "private": False,
                            "default_branch": "main",
                            "description": "Public CLI tool",
                            "language": "TypeScript",
                            "html_url": "https://github.com/andrew/public-cli",
                            "updated_at": "2026-12-21T00:00:00Z",
                            "permissions": {"pull": True, "push": True},
                        },
                    ])
                if path_only == "/repos/andrew/private-core":
                    return self._send(200, {
                        "id": 9001,
                        "full_name": "andrew/private-core",
                        "name": "private-core",
                        "private": True,
                        "default_branch": "main",
                        "description": "Private core service",
                        "language": "Python",
                        "html_url": "https://github.com/andrew/private-core",
                    })
                if path_only == "/repos/andrew/private-core/contents":
                    return self._send(200, [
                        {"name": "README.md", "type": "file"},
                        {"name": "package.json", "type": "file"},
                        {"name": "requirements.txt", "type": "file"},
                        {"name": "src", "type": "dir"},
                    ])
                if path_only == "/repos/andrew/private-core/contents/package.json":
                    pkg = json.dumps({"name": "private-core", "dependencies": {"react": "^19.0.0", "vite": "^6.0.0"}})
                    return self._send(200, {"encoding": "base64", "content": base64.b64encode(pkg.encode()).decode()})
                if path_only == "/repos/andrew/private-core/contents/requirements.txt":
                    reqs = "fastapi>=0.115.0\nhttpx>=0.27.0\n# comment\n"
                    return self._send(200, {"encoding": "base64", "content": base64.b64encode(reqs.encode()).decode()})
                if path_only == "/repos/andrew/private-core/contents/README.md":
                    rd = "# Private Core\nInternal platform service."
                    return self._send(200, {"encoding": "base64", "content": base64.b64encode(rd.encode()).decode()})
                return self._send(404, {"message": "Not Found"})

        self._httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._httpd.server_address[1]}"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def close(self):
        self._httpd.shutdown()
        self._httpd.server_close()


class V040WorkflowBrowserBrainstormTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.data_dir = self.root / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.sample_proj = self.root / "sample-local-project"
        self.sample_proj.mkdir()
        (self.sample_proj / "package.json").write_text(
            json.dumps({"name": "sample-local-project", "dependencies": {"express": "^4.19.0", "zod": "^3.23.0"}}),
            encoding="utf-8",
        )
        (self.sample_proj / "requirements.txt").write_text("fastapi>=0.115.0\nuvicorn>=0.32.0\n", encoding="utf-8")
        (self.sample_proj / "README.md").write_text("# Sample Local Project\nA local folder with no .git yet.\n", encoding="utf-8")

        self.old_env = {k: os.environ.get(k) for k in ("FS_CORP_DATA_DIR", "GEMINI_API_KEY", "GITHUB_TOKEN", "GH_TOKEN", "FS_CORP_ALLOW_LOCAL_DRIVE_BROWSE")}
        os.environ["FS_CORP_DATA_DIR"] = str(self.data_dir)
        os.environ.pop("GEMINI_API_KEY", None)
        os.environ.pop("GITHUB_TOKEN", None)
        os.environ.pop("GH_TOKEN", None)
        os.environ.pop("FS_CORP_ALLOW_LOCAL_DRIVE_BROWSE", None)

        self.mock_gemini = _MockGeminiServer()
        self.mock_gh = _MockGitHubPatServer()
        self.old_gh_api = github_pat.GITHUB_API_BASE
        github_pat.GITHUB_API_BASE = self.mock_gh.url

        self.company = Company(str(self.data_dir / "company.db"))
        self.owner_tok = "owner-v040-tok"
        self.company.register_identity("human-ceo", "owner", self.owner_tok, ["*"])
        self.company.bootstrap_starter_workspace("human-ceo")
        # Connect live mock Gemini profile
        set_local_secret(self.data_dir, "GEMINI_API_KEY", "AIzaSyV040TestKey")
        self.company.upsert_model_profile(
            "human-ceo",
            "google-gemini",
            {
                "provider": "gemini",
                "model": "gemini-3-flash-preview",
                "base_url": self.mock_gemini.url,
                "credential_ref": "GEMINI_API_KEY",
                "capabilities": ["text", "reasoning", "code_generation", "code_review", "planning"],
                "allowed_data": ["public", "internal"],
                "enabled": True,
                "thinking_level": "medium",
            },
        )
        self.hdr = {"Authorization": f"Bearer {self.owner_tok}"}

    def tearDown(self):
        github_pat.GITHUB_API_BASE = self.old_gh_api
        self.mock_gemini.close()
        self.mock_gh.close()
        self.company.close()
        for k, v in self.old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self._tmp.cleanup()

    def test_wizard_fulfills_all_dependencies_attaches_local_folder_and_starts_workers(self):
        app = create_app(self.company, fstech_auth=FsTechAuthClient(auth_url=""), desktop_mode=True)
        client = TestClient(app)

        # Fresh starter workspace has vacant heads & dormant product department!
        payload = {
            "title": "Local App Upgrade",
            "project_id": "local-app-upgrade",
            "domain": "software",
            "classification": "internal",
            "brief": "Upgrade our local sample project with API routes and independent QC.",
            "acceptance_criteria": "Deliverables stored with SHA-256 hash and QC passes.",
            "auto_activate_departments": True,
            "auto_add_policy_grant": True,
            "auto_staff_vacant_heads": True,
            "auto_wire_models": True,
            "start_workers": True,
            "department_budgets": {"engineering": 500, "product": 300, "quality": 200},
            "tasks": [
                {"key": "task-1", "department_id": "engineering", "title": "Implement API routes", "brief": "Build routes", "depends_on": []},
                {"key": "task-2", "department_id": "product", "title": "Write UX spec", "brief": "Write spec", "depends_on": []},
                {"key": "task-3", "department_id": "quality", "title": "QC inspection", "brief": "Verify deliverables", "depends_on": ["task-1"]},
            ],
            "repository": {
                "source": "local_path",
                "key": str(self.sample_proj),
                "department_id": "engineering",
                "mode": "proposal",
                "budget": 300,
            },
        }

        pre = client.post("/api/v1/projects/wizard/preflight", headers=self.hdr, json={"payload": payload})
        self.assertEqual(pre.status_code, 200, pre.text)
        self.assertTrue(pre.json()["ready"], pre.json())

        launched = client.post(
            "/api/v1/projects/wizard/launch",
            headers={**self.hdr, "Idempotency-Key": "wiz-v040-1"},
            json={"payload": payload},
        )
        self.assertEqual(launched.status_code, 200, launched.text)
        res = launched.json()["result"]
        self.assertTrue(res["ok"])
        self.assertEqual(res["project_id"], "local-app-upgrade")
        # All 3 vacant heads were auto-staffed!
        self.assertGreaterEqual(len(res["staffed_heads"]), 3)
        # Dormant 'product' department was auto-activated!
        self.assertIn("product", res["activated_departments"])
        # Onboarding courses were certified through official auditable HR review!
        self.assertGreaterEqual(len(res["certified_onboarding"]), 3)
        # Dispatches are actively assigned to seated department leads (NOT blocked_vacant_head or stuck queued!)
        for d in res["dispatches"]:
            self.assertEqual(d["status"], "assigned")
            self.assertTrue(d["head_principal_id"])
            self.assertTrue(d.get("assignee"))
            self.assertTrue(d.get("queue_task_id"))
        # Non-Git local folder was cleanly snapshotted into isolated bare review repo without modifying original!
        self.assertIsNotNone(res["repository_assignment"])
        self.assertEqual(res["repository_assignment"]["source"], "local_path")
        self.assertFalse((self.sample_proj / ".git").exists())
        # Workers ACTUALLY assigned, started, and executed ALL waves (task-1, task-2 AND dependent task-3)!
        self.assertEqual(len(res["tasks"]), 3)
        self.assertEqual(len(res["deliverables"]), 3)  # All 3 tasks executed across topological waves!
        self.assertGreaterEqual(res["live_calls_succeeded"], 3)
        self.assertGreaterEqual(len(res["qc_inspections"]), 2)
        # Verify persisted tasks, deliverables, and repo assignment appear on GET /api/v1/projects/{id}
        detail = client.get("/api/v1/projects/local-app-upgrade", headers=self.hdr).json()
        self.assertEqual(len(detail["repository_assignments"]), 1)
        self.assertTrue(any(t.get("deliverable_text") for t in detail["tasks"]))
        db_tasks = self.company.db.execute("SELECT COUNT(*) FROM tasks WHERE project='local-app-upgrade'").fetchone()[0]
        db_arts = self.company.db.execute("SELECT COUNT(*) FROM artifacts WHERE project='local-app-upgrade'").fetchone()[0]
        self.assertGreaterEqual(db_tasks, 3)
        self.assertGreaterEqual(db_arts, 3)

    def test_local_drive_browser_and_hosted_fail_closed_security(self):
        # 1. Hosted mode (desktop_mode=False) fails closed on local drive browse!
        app_hosted = create_app(self.company, fstech_auth=FsTechAuthClient(auth_url=""), desktop_mode=False)
        c_hosted = TestClient(app_hosted)
        st_hosted = c_hosted.get("/api/v1/local-drive/status", headers=self.hdr)
        self.assertEqual(st_hosted.status_code, 200)
        self.assertFalse(st_hosted.json()["allowed"])
        self.assertEqual(c_hosted.get("/api/v1/local-drive/browse", headers=self.hdr).status_code, 403)

        # 2. Desktop mode allows safe browsing & dependency inspection
        app_desk = create_app(self.company, fstech_auth=FsTechAuthClient(auth_url=""), desktop_mode=True)
        c_desk = TestClient(app_desk)
        br = c_desk.get(f"/api/v1/local-drive/browse?path={self.root}", headers=self.hdr)
        self.assertEqual(br.status_code, 200, br.text)
        names = [d["name"] for d in br.json()["directories"]]
        self.assertIn("sample-local-project", names)

        insp = c_desk.get(f"/api/v1/local-drive/inspect?path={self.sample_proj}", headers=self.hdr)
        self.assertEqual(insp.status_code, 200, insp.text)
        dep_names = {d["name"] for d in insp.json()["dependencies"]}
        self.assertTrue({"express", "zod", "fastapi", "uvicorn"}.issubset(dep_names))
        self.assertTrue(insp.json()["untrusted_task_data"])

        # Sensitive OS directory is strictly denied
        self.assertEqual(c_desk.get("/api/v1/local-drive/browse?path=/etc", headers=self.hdr).status_code, 403)

    def test_github_pat_private_repos_and_dependency_extraction_without_github_app(self):
        app = create_app(self.company, fstech_auth=FsTechAuthClient(auth_url=""), desktop_mode=True)
        client = TestClient(app)

        # Without GITHUB_TOKEN, fails closed cleanly
        st0 = client.get("/api/v1/github-pat/status", headers=self.hdr).json()
        self.assertFalse(st0["configured"])
        self.assertEqual(client.get("/api/v1/github-pat/repos", headers=self.hdr).status_code, 403)

        # Save GITHUB_TOKEN via API Manager backend -> immediately works!
        mgr = ApiManagerBackend(data_dir=self.data_dir)
        try:
            mgr.save_api_key("GITHUB_TOKEN", "ghp_valid_private_token")
            tested = mgr.test_api_key("GITHUB_TOKEN")
            self.assertTrue(tested["ok"], tested)
            self.assertEqual(tested["login"], "andrew")
            self.assertEqual(tested["private_repo_count"], 3)
        finally:
            mgr.close()

        st1 = client.get("/api/v1/github-pat/status", headers=self.hdr).json()
        self.assertTrue(st1["connected"])
        self.assertEqual(st1["login"], "andrew")

        repos_res = client.get("/api/v1/github-pat/repos", headers=self.hdr)
        self.assertEqual(repos_res.status_code, 200, repos_res.text)
        repos = repos_res.json()["repositories"]
        self.assertTrue(any(r["full_name"] == "andrew/private-core" and r["private"] for r in repos))

        insp_res = client.get("/api/v1/github-pat/inspect?repo=andrew/private-core", headers=self.hdr)
        self.assertEqual(insp_res.status_code, 200, insp_res.text)
        insp = insp_res.json()
        self.assertTrue(insp["private"])
        dep_names = {d["name"] for d in insp["dependencies"]}
        self.assertTrue({"react", "vite", "fastapi", "httpx"}.issubset(dep_names))

    def test_collaborative_brainstorming_ceo_interjection_sidebar_approve_and_pending_decisions(self):
        # Staff 3 employees across different departments
        self.company.hire_employee("human-ceo", "emp-eng", "engineering:CTO", "Elena Eng", {}, "Systems architect")
        self.company.hire_employee("human-ceo", "emp-prod", "product:Product Manager", "Marcus Prod", {}, "Product strategist")
        self.company.hire_employee("human-ceo", "emp-qc", "quality:Quality Inspector", "Quinn QC", {}, "QA lead")
        self.company.appoint_head("human-ceo", "engineering", "emp-eng")
        self.company.appoint_head("human-ceo", "quality", "emp-qc")

        app = create_app(self.company, fstech_auth=FsTechAuthClient(auth_url=""), desktop_mode=True)
        client = TestClient(app)

        # 1. Start a FREEFORM brainstorming meeting (NO existing project_id required!) with any 3 employees + local folder context
        start = client.post(
            "/api/v1/meetings/start",
            headers={**self.hdr, "Idempotency-Key": "bs-start-1"},
            json={"payload": {
                "project_id": None,
                "topic": "Brainstorm a new local-first analytics dashboard",
                "participants": ["emp-eng", "emp-prod", "emp-qc"],
                "limit": 4,
                "repository": {"source": "local_path", "key": str(self.sample_proj)},
            }},
        )
        self.assertEqual(start.status_code, 200, start.text)
        mid = start.json()["result"]["id"]
        self.assertEqual(start.json()["result"]["mode"], "brainstorm")

        # 2. First employee turn
        t0 = client.post(
            "/api/v1/meetings/turn",
            headers={**self.hdr, "Idempotency-Key": "bs-t0"},
            json={"payload": {"id": mid, "index": 0}},
        )
        self.assertEqual(t0.status_code, 200, t0.text)

        # 3. CEO interjects mid-meeting with a new constraint!
        ceo_msg = client.post(
            "/api/v1/meetings/ceo_message",
            headers={**self.hdr, "Idempotency-Key": "bs-ceo-1"},
            json={"payload": {"id": mid, "message": "Let's keep total budget under $15 and attach our local project folder."}},
        )
        self.assertEqual(ceo_msg.status_code, 200, ceo_msg.text)

        # 4. Next employee responds directly to CEO's input
        t2 = client.post(
            "/api/v1/meetings/turn",
            headers={**self.hdr, "Idempotency-Key": "bs-t2"},
            json={"payload": {"id": mid, "index": 2}},
        )
        self.assertEqual(t2.status_code, 200, t2.text)
        self.assertIn("keep total budget under $15", json.dumps(self.mock_gemini.calls[-1]))

        # 5. Synthesize editable Meeting Summary & Dependencies into Sidebar
        synth = client.post(
            "/api/v1/meetings/synthesize",
            headers={**self.hdr, "Idempotency-Key": "bs-synth-1"},
            json={"payload": {"id": mid}},
        )
        self.assertEqual(synth.status_code, 200, synth.text)
        plan = synth.json()["result"]["plan"]
        preflight = synth.json()["result"]["preflight"]
        self.assertEqual(plan["title"], "Pulse Analytics Dashboard")
        self.assertTrue(preflight["ready"])
        self.assertGreaterEqual(len(plan["tasks"]), 2)

        # 6. Path A: Send Dependencies & Projected Budgets to CEO Pending Decisions Inbox -> edit budget -> Approve & Start!
        queued = client.post(
            "/api/v1/meetings/queue_decisions",
            headers={**self.hdr, "Idempotency-Key": "bs-queue-1"},
            json={"payload": {"id": mid, "plan": plan}},
        )
        self.assertEqual(queued.status_code, 200, queued.text)
        dec_id = queued.json()["result"]["decision_id"]

        inbox = client.get("/api/v1/decisions/inbox", headers=self.hdr).json()["items"]
        kickoff_item = next((i for i in inbox if i["id"] == dec_id and i["kind"] == "project_kickoff"), None)
        self.assertIsNotNone(kickoff_item)

        # CEO edits projected engineering budget to $7.50 (750 cents) and approves right from Pending Decisions!
        edited_plan = json.loads(json.dumps(plan))
        edited_plan["department_budgets"]["engineering"] = 750
        approved_dec = client.post(
            f"/api/v1/meetings/decisions/{dec_id}/decide",
            headers={**self.hdr, "Idempotency-Key": "bs-decide-1"},
            json={"payload": {"decision": "approved", "plan": edited_plan}},
        )
        self.assertEqual(approved_dec.status_code, 200, approved_dec.text)
        launch_a = approved_dec.json()["result"]["launch"]
        self.assertEqual(launch_a["total_budget_cents"], 1250)  # 750 + 300 + 200
        self.assertGreaterEqual(len(launch_a["deliverables"]), 2)

        # Decision is now cleared from Pending Decisions
        inbox_after = client.get("/api/v1/decisions/inbox", headers=self.hdr).json()["items"]
        self.assertFalse(any(i["id"] == dec_id for i in inbox_after))

        # 7. Path B: Direct 1-click Approve & Start right from Meeting Summary Sidebar (new project slug!)
        sidebar_plan = json.loads(json.dumps(plan))
        sidebar_plan["project_id"] = "pulse-analytics-sidebar"
        sidebar_plan["department_budgets"]["engineering"] = 800
        approved_sb = client.post(
            "/api/v1/meetings/approve_plan",
            headers={**self.hdr, "Idempotency-Key": "bs-approve-sb-1"},
            json={"payload": {"id": mid, "plan": sidebar_plan}},
        )
        self.assertEqual(approved_sb.status_code, 200, approved_sb.text)
        launch_b = approved_sb.json()["result"]["launch"]
        self.assertEqual(launch_b["project_id"], "pulse-analytics-sidebar")
        self.assertGreaterEqual(len(launch_b["tasks"]), 3)
        self.assertGreaterEqual(len(launch_b["deliverables"]), 2)

        # End meeting cleanly
        self.assertEqual(
            client.post(
                "/api/v1/meetings/end",
                headers={**self.hdr, "Idempotency-Key": "bs-end-1"},
                json={"payload": {"id": mid}},
            ).status_code,
            200,
        )

    def test_v041_browser_folder_upload_inline_pat_live_attendee_edit_and_run_queued(self):
        # 1. Hosted mode (desktop_mode=False) still blocks server drive browse (403),
        #    while allowing browser-picked folder upload into isolated data_dir/uploaded-projects!
        app_hosted = create_app(self.company, fstech_auth=FsTechAuthClient(auth_url=""), desktop_mode=False)
        client = TestClient(app_hosted)
        self.assertEqual(client.get("/api/v1/local-drive/browse", headers=self.hdr).status_code, 403)

        up = client.post(
            "/api/v1/local-drive/upload-folder",
            headers={**self.hdr, "Idempotency-Key": "up-folder-1"},
            json={"payload": {
                "folder_name": "hosted-web-app",
                "files": [
                    {"path": "hosted-web-app/package.json", "content": json.dumps({"name": "hosted-web-app", "dependencies": {"react": "^19.0.0", "vite": "^6.0.0"}})},
                    {"path": "hosted-web-app/README.md", "content": "# Hosted Web App\nUploaded via browser folder picker."},
                    {"path": "hosted-web-app/.env", "content": "SECRET_SHOULD_BE_SKIPPED=1"},
                ],
            }},
        )
        self.assertEqual(up.status_code, 200, up.text)
        up_res = up.json()["result"]
        self.assertEqual(up_res["name"], "hosted-web-app")
        self.assertEqual(up_res["files_saved"], 2)  # .env strictly skipped!
        self.assertEqual(up_res["files_skipped"], 1)
        dep_names = {d["name"] for d in up_res["dependencies"]}
        self.assertTrue({"react", "vite"}.issubset(dep_names))

        # 2. Inline GitHub PAT connect & disconnect (never returns token value)
        conn = client.post(
            "/api/v1/github-pat/connect",
            headers=self.hdr,
            json={"payload": {"token": "ghp_valid_private_token"}},
        )
        self.assertEqual(conn.status_code, 200, conn.text)
        self.assertTrue(conn.json()["connected"])
        self.assertEqual(conn.json()["login"], "andrew")
        self.assertNotIn("ghp_valid_private_token", conn.text)

        disc = client.delete("/api/v1/github-pat/connect", headers=self.hdr)
        self.assertEqual(disc.status_code, 200, disc.text)
        self.assertFalse(disc.json()["connected"])

        # 3. Live attendee editing (update_participants) & close_existing on stale open meeting
        e1 = self.company.hire_employee(self.company.ceo, "eng-v41", "engineering:CTO", "Elena V", {"seniority": "senior"}, "Systems")
        e2 = self.company.hire_employee(self.company.ceo, "prod-v41", "product:Product Manager", "Sam V", {"seniority": "senior"}, "Product")
        e3 = self.company.hire_employee(self.company.ceo, "qc-v41", "quality:QC Inspector", "Priya V", {"seniority": "senior"}, "QA")
        self.company.appoint_head(self.company.ceo, "engineering", e1["id"])
        self.company.appoint_head(self.company.ceo, "product", e2["id"])
        self.company.appoint_head(self.company.ceo, "quality", e3["id"])

        m1 = client.post(
            "/api/v1/meetings/start",
            headers={**self.hdr, "Idempotency-Key": "m41-start-1"},
            json={"payload": {"topic": "Initial brainstorm", "participants": [e1["id"]], "limit": 6}},
        )
        self.assertEqual(m1.status_code, 200, m1.text)
        mid1 = m1.json()["result"]["id"]

        # Update attendees live mid-meeting to add e2 & e3!
        upd = client.post(
            "/api/v1/meetings/update_participants",
            headers={**self.hdr, "Idempotency-Key": "m41-upd-1"},
            json={"payload": {"id": mid1, "participants": [e1["id"], e2["id"], e3["id"]]}},
        )
        self.assertEqual(upd.status_code, 200, upd.text)
        self.assertEqual(len(upd.json()["result"]["participants"]), 3)

        # Start a fresh meeting with close_existing=True cleanly closes mid1 and opens mid2!
        m2 = client.post(
            "/api/v1/meetings/start",
            headers={**self.hdr, "Idempotency-Key": "m41-start-2"},
            json={"payload": {"topic": "Fresh brainstorm", "participants": [e2["id"], e3["id"]], "limit": 6, "close_existing": True}},
        )
        self.assertEqual(m2.status_code, 200, m2.text)
        hist = client.get("/api/v1/meetings", headers=self.hdr).json()["items"]
        by_id = {m["id"]: m for m in hist}
        self.assertEqual(by_id[mid1]["status"], "closed")
        self.assertEqual(by_id[m2.json()["result"]["id"]]["status"], "open")

        # 4. Run queued project tasks endpoint executes pending queued work on demand
        wiz = client.post(
            "/api/v1/projects/wizard/launch",
            headers={**self.hdr, "Idempotency-Key": "m41-wiz-1"},
            json={"payload": {
                "title": "Run Queued Demo",
                "project_id": "run-queued-demo",
                "brief": "Verify on-demand execution of pending queued tasks.",
                "department_budgets": {"engineering": 500, "quality": 200},
                "start_workers": False,
                "tasks": [{"key": "t1", "department_id": "engineering", "title": "Build module", "depends_on": []}],
            }},
        )
        self.assertEqual(wiz.status_code, 200, wiz.text)
        # Queue a task explicitly and run it via /run-queued
        self.company.queue_task(e1["id"], "run-queued-demo", "draft", 100, "run-queued-demo-manual-1")
        rq = client.post(
            "/api/v1/projects/run-queued-demo/run-queued",
            headers={**self.hdr, "Idempotency-Key": "m41-rq-1"},
            json={"payload": {"use_live_model": True}},
        )
        self.assertEqual(rq.status_code, 200, rq.text)
        self.assertEqual(len(rq.json()["result"]["executed"]), 1)
        self.assertEqual(rq.json()["result"]["executed"][0]["status"], "produced")


if __name__ == "__main__":
    unittest.main()
