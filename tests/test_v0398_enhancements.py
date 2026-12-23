"""Regression tests for FS-Corporation v0.3.98 enhancements.

Verifies:
1. Gemini 404 retired-model auto-resolution, caching, Boardroom failover & profile repair.
2. Persisted 4x4 default hallway floorplan & safe auto-upgrade of unmodified legacy 8x6 plans.
3. Project & Proposal Wizard preflight dependency/cycle/budget gates & atomic launch.
4. Event-backed Office Metrics (honest Baseline empty state + confirmed event scoring).
5. Custom Departments with context, rules, goals, acyclic chain of command, starter positions & auto-place room.
6. CEO Desk Campus Edit Sidebar (hidden by default) & new UI assets.
"""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest

from fastapi.testclient import TestClient

from company.core import Company
from company.model_provider import clear_gemini_model_cache, complete
from company.service import create_app


class _RetiredGeminiServer:
    """Loopback mock Gemini v1beta server simulating retired gemini-2.5-pro -> gemini-3.8-flash."""

    def __init__(self):
        self.calls: list[str] = []
        self.fail_models: dict[str, int] = {}
        srv = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def do_GET(self):
                if "/models" in self.path:
                    payload = {
                        "models": [
                            {"name": "models/gemini-3.8-flash", "supportedGenerationMethods": ["generateContent"]},
                            {"name": "models/gemini-3.5-flash", "supportedGenerationMethods": ["generateContent"]},
                            {"name": "models/gemini-2.5-pro", "supportedGenerationMethods": ["generateContent"]},
                            {"name": "models/gemini-3.8-flash-tts", "supportedGenerationMethods": ["generateContent"]},
                        ]
                    }
                    raw = json.dumps(payload).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(raw)
                    return
                self.send_response(404)
                self.end_headers()

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                _ = self.rfile.read(length)
                model = self.path.split("/models/")[-1].split(":")[0]
                srv.calls.append(model)
                if model in srv.fail_models:
                    code = srv.fail_models[model]
                    self.send_response(code)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    if code == 404 and model == "gemini-2.5-pro":
                        err = {
                            "error": {
                                "code": 404,
                                "message": (
                                    "This model models/gemini-2.5-pro is no longer available to new users. "
                                    "Please update your code to use models/gemini-3.8-flash for the latest features."
                                ),
                                "status": "NOT_FOUND",
                            }
                        }
                    else:
                        err = {"error": {"code": code, "message": f"Simulated HTTP {code} for {model}"}}
                    self.wfile.write(json.dumps(err).encode())
                    return
                body = {
                    "candidates": [{
                        "content": {
                            "role": "model",
                            "parts": [{
                                "text": (
                                    "Elena, I reviewed the scope and risks. We should lock the API schema first, "
                                    "run targeted unit tests for every edge case, and hand the diff to Quality Control "
                                    "for independent verification before requesting owner approval."
                                )
                            }],
                        },
                        "finishReason": "STOP",
                    }],
                    "usageMetadata": {"promptTokenCount": 120, "candidatesTokenCount": 90, "totalTokenCount": 210},
                }
                raw = json.dumps(body).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(raw)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base_url = f"http://127.0.0.1:{self._server.server_address[1]}/v1beta"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def close(self):
        self._server.shutdown()
        self._server.server_close()


class V0398EnhancementsTests(unittest.TestCase):
    def setUp(self):
        clear_gemini_model_cache()
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "company.db"
        self.token_path = Path(self.tmp.name) / "owner.token"
        self.mock = _RetiredGeminiServer()
        self._old_env = {k: os.environ.get(k) for k in ("GEMINI_API_KEY", "GEMINI_BASE_URL")}
        os.environ["GEMINI_API_KEY"] = "test-gemini-key"
        os.environ["GEMINI_BASE_URL"] = self.mock.base_url
        self.company = Company(str(self.db_path))
        self.company.bootstrap_starter_workspace()
        self.token = "v0398-owner-test-token"
        self.company.register_identity(self.company.ceo, "owner", self.token, ["*"])
        self.app = create_app(self.company)
        self.client = TestClient(self.app)
        self.hdr = {"Authorization": f"Bearer {self.token}"}

    def tearDown(self):
        self.company.close()
        self.mock.close()
        clear_gemini_model_cache()
        for k, v in self._old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.tmp.cleanup()

    def test_gemini_retired_404_auto_resolves_caches_and_boardroom_succeeds(self):
        self.mock.fail_models = {"gemini-2.5-pro": 404}
        prof = {
            "provider": "gemini",
            "model": "gemini-2.5-pro",
            "base_url": self.mock.base_url,
            "credential_ref": "GEMINI_API_KEY",
            "thinking_level": "high",
            "max_tokens": 512,
            "capabilities": ["text"],
            "allowed_data": ["public", "internal"],
        }
        out1 = complete("google-gemini", prof, "Summarize next steps")
        self.assertEqual(out1["model"], "gemini-3.8-flash")
        self.assertEqual(out1.get("auto_resolved_from"), "gemini-2.5-pro")
        self.assertEqual(self.mock.calls, ["gemini-2.5-pro", "gemini-3.8-flash"])

        # Second call uses cache directly without hitting 404 again
        self.mock.calls.clear()
        out2 = complete("google-gemini", prof, "Continue summary")
        self.assertEqual(out2["model"], "gemini-3.8-flash")
        self.assertEqual(self.mock.calls, ["gemini-3.8-flash"])

        # Now verify full Boardroom start + turn works even with profile saved as retired gemini-2.5-pro
        clear_gemini_model_cache()
        r_prof = self.client.post(
            "/api/v1/model-profiles",
            headers=self.hdr,
            json={"payload": {"id": "google-gemini", **prof, "enabled": True}},
        )
        self.assertEqual(r_prof.status_code, 200, r_prof.text)
        self.client.post(
            "/api/v1/model-assignments",
            headers=self.hdr,
            json={"payload": {"scope_kind": "company", "scope_id": "default", "profile_id": "google-gemini"}},
        )
        self.client.post(
            "/api/v1/projects",
            headers={**self.hdr, "Idempotency-Key": "p-meet-1"},
            json={"payload": {"id": "boardroom-proj", "brief": "Test resilient boardroom turns"}},
        )
        e1 = self.company.hire_employee(self.company.ceo, "eng-elena", "engineering:CTO", "Elena", {"seniority": "senior"}, "Arch")
        e2 = self.company.hire_employee(self.company.ceo, "qc-liam", "quality:QC Inspector", "Liam", {"seniority": "senior"}, "QA")
        r_start = self.client.post(
            "/api/v1/meetings/start",
            headers={**self.hdr, "Idempotency-Key": "m-start-1"},
            json={"payload": {
                "project_id": "boardroom-proj",
                "topic": "Verify Gemini 404 boardroom continuation",
                "participants": [e1["id"], e2["id"]],
                "limit": 4,
            }},
        )
        self.assertEqual(r_start.status_code, 200, r_start.text)
        mid = r_start.json()["result"]["id"]

        r_turn = self.client.post(
            "/api/v1/meetings/turn",
            headers={**self.hdr, "Idempotency-Key": "m-turn-0"},
            json={"payload": {"id": mid, "index": 0}},
        )
        self.assertEqual(r_turn.status_code, 200, r_turn.text)
        self.assertEqual(r_turn.json()["result"]["model"], "gemini-3.8-flash")

        # Verify one-click repair-retired upgrades the saved DB profile cleanly
        r_rep = self.client.post(
            "/api/v1/model-profiles/repair-retired",
            headers={**self.hdr, "Idempotency-Key": "rep-1"},
            json={"payload": {"live": True}},
        )
        self.assertEqual(r_rep.status_code, 200, r_rep.text)
        repaired = r_rep.json()["result"]["repaired"]
        self.assertTrue(any(item["profile_id"] == "google-gemini" and item["to_model"] == "gemini-3.8-flash" for item in repaired))

    def test_default_4x4_hallway_floorplan_and_legacy_auto_upgrade(self):
        # Fresh bootstrap already built the persisted 4x4 hallway floorplan!
        hq = self.company.headquarters()
        plans = hq["floorplans"]
        self.assertEqual(len(plans), 1)
        fp = plans[0]
        self.assertEqual(fp["grid_cols"], 4)
        self.assertEqual(fp["grid_rows"], 4)
        boardroom = next(r for r in fp["rooms"] if r["room_type"] == "boardroom")
        self.assertEqual((boardroom["grid_x"], boardroom["grid_y"], boardroom["width"], boardroom["height"]), (1, 1, 2, 1))
        self.assertEqual(boardroom["label"], "Conference room")

        # Simulate an unmodified legacy 8x6 Default headquarters DB and verify auto-upgrade preserves room IDs
        with tempfile.TemporaryDirectory() as td:
            legacy_db = Path(td) / "legacy.db"
            c = Company(str(legacy_db))
            c.seed_catalog(Path(__file__).resolve().parents[1] / "config" / "departments.json")
            depts = [dict(r) for r in c.db.execute("SELECT id,name,room_type FROM departments WHERE status!='retired' ORDER BY display_order,id")]
            lp = c.create_floorplan(c.ceo, "Default headquarters", 8, 6, None)
            orig_ids = set()
            for idx, d in enumerate(depts):
                rm = c.upsert_floorplan_room(
                    c.ceo, lp["id"], department_id=d["id"], room_type=d["room_type"],
                    label=d["name"], grid_x=idx % 8, grid_y=idx // 8, width=1, height=1, capacity=1,
                )
                orig_ids.add(rm["id"])
            c.bootstrap_starter_workspace()
            upgraded = c.get_floorplan(lp["id"])
            self.assertEqual(upgraded["grid_cols"], 4)
            self.assertEqual(upgraded["grid_rows"], 4)
            self.assertEqual({r["id"] for r in upgraded["rooms"]}, orig_ids)
            br = next(r for r in upgraded["rooms"] if r["room_type"] == "boardroom")
            self.assertEqual((br["grid_x"], br["grid_y"], br["width"]), (1, 1, 2))
            c.close()

    def test_project_wizard_preflight_gates_and_atomic_launch(self):
        # 1) Preflight rejects circular dependencies and excessive budgets
        bad = self.client.post(
            "/api/v1/projects/wizard/preflight",
            headers=self.hdr,
            json={"payload": {
                "title": "Cycle Test",
                "project_id": "cycle-test",
                "brief": "Test failing closed on circular task dependency graphs.",
                "department_budgets": {"engineering": 999999999, "quality": 100},
                "tasks": [
                    {"key": "t1", "department_id": "engineering", "title": "A", "depends_on": ["t2"]},
                    {"key": "t2", "department_id": "quality", "title": "B", "depends_on": ["t1"]},
                ],
            }},
        )
        self.assertEqual(bad.status_code, 200, bad.text)
        bdata = bad.json()
        self.assertFalse(bdata["ready"])
        self.assertTrue(any("Circular task dependency" in b for b in bdata["blockers"]))
        self.assertTrue(any("exceeds remaining company budget" in b for b in bdata["blockers"]))

        # 2) Valid multi-department wizard launch (including dormant 'product' auto-activation + dependency handoff)
        valid_payload = {
            "title": "Telemetry Hub",
            "project_id": "telemetry-hub",
            "domain": "software",
            "classification": "internal",
            "brief": "Build telemetry API, product spec, and independent QC review.",
            "acceptance_criteria": "All tests pass and independent QC approves.",
            "auto_activate_departments": True,
            "auto_add_policy_grant": True,
            "department_budgets": {"product": 150, "engineering": 300, "quality": 100},
            "tasks": [
                {"key": "spec", "department_id": "product", "title": "Write API spec", "depends_on": []},
                {"key": "build", "department_id": "engineering", "title": "Implement API", "depends_on": ["spec"]},
                {"key": "qc", "department_id": "quality", "title": "Inspect diff", "depends_on": ["build"]},
            ],
        }
        pre = self.client.post("/api/v1/projects/wizard/preflight", headers=self.hdr, json={"payload": valid_payload})
        self.assertEqual(pre.status_code, 200)
        self.assertTrue(pre.json()["ready"], pre.json())

        launched = self.client.post(
            "/api/v1/projects/wizard/launch",
            headers={**self.hdr, "Idempotency-Key": "wiz-launch-1"},
            json={"payload": valid_payload},
        )
        self.assertEqual(launched.status_code, 200, launched.text)
        res = launched.json()["result"]
        self.assertEqual(res["project_id"], "telemetry-hub")
        self.assertIn("product", res["activated_departments"])
        self.assertEqual(len(res["dispatches"]), 3)
        self.assertEqual(len(res["cross_department_requests"]), 2)

    def test_office_metrics_honest_baseline_and_confirmed_events(self):
        # Empty company must return honest Baseline (None scores, 0 data points)
        r0 = self.client.get("/api/v1/metrics/office?period_days=30", headers=self.hdr)
        self.assertEqual(r0.status_code, 200, r0.text)
        m0 = r0.json()
        self.assertEqual(m0["source"], "persisted_events")
        self.assertEqual(m0["overall"]["status"], "baseline")
        self.assertIsNone(m0["overall"]["health_index"])
        self.assertIsNone(m0["overall"]["harmony"])

        # Add real persisted employee, review, goal & training -> metrics transition to measured!
        emp = self.company.hire_employee(self.company.ceo, "eng-aria", "engineering:CTO", "Aria", {"seniority": "senior"}, "Systems")
        self.company.appoint_head(self.company.ceo, "engineering", emp["id"])
        self.company.record_performance_review(self.company.ceo, emp["id"], 4, "Strong initial delivery")
        self.company.record_performance_review(self.company.ceo, emp["id"], 5, "Excellent collaboration")
        self.company.set_performance_goal(self.company.ceo, emp["id"], "Ship API", 100, "2026-Q4")

        r1 = self.client.get("/api/v1/metrics/office?period_days=30", headers=self.hdr)
        self.assertEqual(r1.status_code, 200)
        m1 = r1.json()
        self.assertEqual(m1["overall"]["status"], "measured")
        self.assertIsNotNone(m1["overall"]["harmony"])
        eng = next(d for d in m1["departments"] if d["department_id"] == "engineering")
        self.assertEqual(eng["status"], "measured")
        self.assertEqual(eng["evidence"]["reviews_count"], 2)
        aria = next(e for e in m1["employees"] if e["employee_id"] == emp["id"])
        self.assertEqual(aria["trend"], "improving")
        self.assertEqual(aria["harmony"], 90)
        # Untouched department still reports honest baseline!
        legal = next(d for d in m1["departments"] if d["department_id"] == "legal")
        self.assertEqual(legal["status"], "baseline")
        self.assertIsNone(legal["harmony"])

    def test_custom_department_rich_charter_acyclic_chain_and_auto_place_room(self):
        r = self.client.post(
            "/api/v1/org/departments",
            headers={**self.hdr, "Idempotency-Key": "cdept-1"},
            json={"payload": {
                "id": "ai-research",
                "name": "AI Research Lab",
                "head_title": "Chief Research Officer",
                "mission": "Benchmark AI models and routing strategies.",
                "room_type": "research",
                "initially_active": True,
                "parent_department_id": "executive",
                "context": "Operate empirically using offline fixtures and exact token metrics.",
                "rules": ["Cite exact model IDs", "Never bypass independent QC"],
                "goals": ["Publish 2 model reports monthly"],
                "chain_of_command": {"reports_to_seat_id": "seat:executive", "escalation_target": "owner"},
                "accent_color": "#22d3ee",
                "starter_positions": ["Principal Researcher", "Evaluation Engineer"],
                "auto_place_room": True,
            }},
        )
        self.assertEqual(r.status_code, 200, r.text)
        dept = r.json()["result"]
        self.assertEqual(dept["context"], "Operate empirically using offline fixtures and exact token metrics.")
        self.assertEqual(len(dept["rules"]), 2)
        self.assertEqual(dept["accent_color"], "#22d3ee")

        # Verify org list exposes custom context/rules/goals/positions and room was auto-placed at open (3,3) slot!
        org = self.client.get("/api/v1/org", headers=self.hdr).json()
        found = next(d for d in org["departments"] if d["id"] == "ai-research")
        self.assertEqual(found["parent_department_id"], "executive")
        self.assertEqual(len(found["positions"]), 2)
        hq = self.company.headquarters()
        placed = [rm for rm in hq["rooms"] if rm.get("department_id") == "ai-research"]
        self.assertEqual(len(placed), 1)
        self.assertEqual((placed[0]["grid_x"], placed[0]["grid_y"]), (3, 3))

        # Verify circular chain of command is rejected fail-closed!
        r_cyc = self.client.patch(
            "/api/v1/org/departments/executive",
            headers={**self.hdr, "Idempotency-Key": "cdept-cyc"},
            json={"payload": {"parent_department_id": "ai-research"}},
        )
        self.assertEqual(r_cyc.status_code, 422)
        self.assertIn("Circular chain of command", r_cyc.text)

    def test_desk_html_includes_edit_sidebar_wizard_metrics_and_field_help(self):
        html = self.client.get("/desk").text
        for token in (
            'id="hq-edit-sidebar"',
            'id="hq-edit-sidebar-toggle"',
            'id="project-wizard-modal"',
            'id="office-metrics"',
            'id="desk-dept-context"',
            'id="desk-dept-rules"',
            'id="desk-dept-goals"',
            'id="desk-dept-parent"',
            'id="agent-repair-models-btn"',
            '/static/hq/field-help.js',
            '/static/hq/metrics-ui.js',
            '/static/hq/project-wizard.js',
        ):
            self.assertIn(token, html)


if __name__ == "__main__":
    unittest.main()
