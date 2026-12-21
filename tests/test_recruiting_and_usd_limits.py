"""Tests for AI Recruiting Office, per-connection USD dollar spend limits, and direct 3D employee interaction."""
from __future__ import annotations

import http.server
import json
import os
import socketserver
import tempfile
import threading
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from company.core import Company
from company.migrate import HEAD_REVISION, ensure_migrations
from company.service import create_app


class _LoopbackMockGeminiServer:
    """Real HTTP loopback mock implementing Gemini v1beta generateContent."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.next_reply_text: str | None = None
        self.fail_models: dict[str, int] = {}
        parent = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                parent.calls.append({"path": self.path, "body": body})
                for model_key, fail_status in parent.fail_models.items():
                    if model_key in self.path:
                        err = json.dumps({
                            "error": {
                                "code": fail_status,
                                "message": f"Simulated quota/error {fail_status} on {model_key}",
                            }
                        }).encode("utf-8")
                        self.send_response(fail_status)
                        self.send_header("Content-Type", "application/json")
                        self.send_header("Content-Length", str(len(err)))
                        self.end_headers()
                        self.wfile.write(err)
                        return
                prompt_text = ""
                try:
                    prompt_text = body["contents"][0]["parts"][0]["text"]
                except Exception:
                    pass

                if parent.next_reply_text is not None:
                    text = parent.next_reply_text
                elif "Executive Recruiting Director" in prompt_text:
                    text = json.dumps({
                        "candidates": [
                            {
                                "display_name": "Nadia Kowalski",
                                "target_department_id": "engineering",
                                "target_position_id": "engineering:Software Architect",
                                "assign_as_head": True,
                                "headline": "Distributed systems & real-time 3D engine architect",
                                "background": "Built low-latency canvas engines and fault-tolerant APIs for 11 years. Led platform engineering at two developer-tools startups.",
                                "viewpoint": "Clarity in architecture beats cleverness every single week.",
                                "growth_focus": "Cross-division platform governance",
                                "communication_style": "Crisp, visual, and pragmatic",
                                "work_style": "Deep-focus systems builder",
                                "personality_traits": ["Analytical", "Calm under pressure", "Mentoring", "Pragmatic"],
                                "skills": ["Python", "TypeScript", "3D Graphics", "Distributed Systems", "Security"],
                                "sprite": {
                                    "sprite_set": "engineering",
                                    "body": "hoodie",
                                    "palette": "aurora",
                                    "accessories": {"headwear": "headset", "badge": "architect"},
                                },
                            },
                            {
                                "display_name": "Mateo Alvarez",
                                "target_department_id": "product",
                                "target_position_id": "product:Product Manager",
                                "assign_as_head": False,
                                "headline": "Developer-experience product strategist",
                                "background": "Shipped multi-agent workflow suites and enterprise UX redesigns. Partners closely with design and QA.",
                                "viewpoint": "Every click should earn its place on the screen.",
                                "growth_focus": "Executive portfolio roadmap",
                                "communication_style": "Empathetic and structured",
                                "work_style": "Iterative discovery leader",
                                "personality_traits": ["Curious", "Decisive", "User-obsessed", "Collaborative"],
                                "skills": ["Product Strategy", "UX Systems", "Roadmapping", "Analytics"],
                                "sprite": {
                                    "sprite_set": "executive",
                                    "body": "tailored",
                                    "palette": "cosmic",
                                    "accessories": {"eyewear": "glasses", "badge": "lead"},
                                },
                            },
                        ]
                    })
                else:
                    text = "Hey CEO — I'm reviewing the engineering tasks in our room now. Ready to prioritize the 3D engine upgrade as soon as you approve the next sprint."

                payload = {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [{"text": text}],
                            },
                            "finishReason": "STOP",
                        }
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 400,
                        "candidatesTokenCount": 600,
                        "totalTokenCount": 1000,
                    },
                }
                raw = json.dumps(payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        self._httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
        self.port = self._httpd.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}/v1beta"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def close(self):
        self._httpd.shutdown()
        self._httpd.server_close()


class RecruitingAndUsdLimitsTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self._tmp.name)
        self.db_path = str(self.data_dir / "company.db")
        self._env_backup = {
            k: os.environ.get(k)
            for k in (
                "GEMINI_API_KEY",
                "GOOGLE_API_KEY",
                "OPENAI_API_KEY",
                "ANTHROPIC_API_KEY",
                "MODEL_PROVIDER_API_KEY",
                "GEMINI_BASE_URL",
                "FS_CORP_DATA_DIR",
                "FS_CORP_SECRETS_FILE",
            )
        }
        for k in self._env_backup:
            os.environ.pop(k, None)
        os.environ["FS_CORP_DATA_DIR"] = str(self.data_dir)
        self.mock_gemini = _LoopbackMockGeminiServer()

        self.company = Company(self.db_path)
        self.company.bootstrap_starter_workspace()
        self.company.register_identity("human-ceo", "owner", "tok-ceo", ["*"])
        self.company.register_identity(
            "companion-read_only-1",
            "service",
            "tok-ro",
            ["company.read", "audit.read", "consultant.read", "organization.read"],
        )
        self.app = create_app(self.company)
        self.client = TestClient(self.app)
        self.hdr = {"Authorization": "Bearer tok-ceo"}
        self.ro_hdr = {"Authorization": "Bearer tok-ro"}

    def tearDown(self):
        self.mock_gemini.close()
        self.company.close()
        for k, v in self._env_backup.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self._tmp.cleanup()

    def _connect_live_gemini(self, spend_limit_usd: float | None = None, cents_per_1k: int = 50):
        os.environ["GEMINI_API_KEY"] = "test-gemini-key-12345"
        os.environ["GEMINI_BASE_URL"] = self.mock_gemini.base_url
        payload = {
            "provider": "gemini",
            "model": "gemini-2.5-pro",
            "enabled": True,
            "thinking_level": "medium",
            "capabilities": ["text", "code", "reasoning"],
            "allowed_data": ["public", "internal"],
            "credential_ref": "GEMINI_API_KEY",
            "base_url": self.mock_gemini.base_url,
            "cents_per_1k_tokens": cents_per_1k,
        }
        if spend_limit_usd is not None:
            payload["spend_limit_usd"] = spend_limit_usd
        r = self.client.put(
            "/api/v1/model-profiles/gemini-pro-live",
            headers=self.hdr,
            json={"payload": payload},
        )
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["result"]["profile"]

    def test_migration_0031_applied_cleanly_on_file_db(self):
        rev = ensure_migrations(self.db_path)
        self.assertEqual(rev, "0031_recruiting_and_interactions")
        self.assertEqual(HEAD_REVISION, "0031_recruiting_and_interactions")
        tables = {
            r[0]
            for r in self.company.db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        self.assertIn("recruiting_candidates", tables)
        self.assertIn("employee_interactions", tables)

    def test_recruiting_fails_closed_without_active_api_connection(self):
        # Disable any keyless local models so zero API connections are active
        for p in self.company.list_model_profiles():
            if p["enabled"]:
                self.company.set_model_profile_enabled("human-ceo", p["id"], False)
        res = self.client.post(
            "/api/v1/recruiting/generate-candidates",
            headers=self.hdr,
            json={"payload": {"count": 2}},
        )
        self.assertEqual(res.status_code, 403)
        self.assertIn("active AI agent API connection", res.text)

    def test_recruiting_generate_customize_hire_and_interact_end_to_end(self):
        self._connect_live_gemini(spend_limit_usd=10.00, cents_per_1k=50)

        # 1) Openings list shows active API + best_model
        openings = self.client.get("/api/v1/recruiting/openings", headers=self.hdr)
        self.assertEqual(openings.status_code, 200)
        odata = openings.json()
        self.assertTrue(odata["api_connection"]["connected"])
        self.assertEqual(odata["best_model"]["profile_id"], "gemini-pro-live")
        self.assertGreater(odata["vacant_count"], 0)

        # 2) Auto-generate AI candidates using best available model
        gen = self.client.post(
            "/api/v1/recruiting/generate-candidates",
            headers=self.hdr,
            json={"payload": {"count": 2, "focus_notes": "Prioritize 3D systems and UX clarity"}},
        )
        self.assertEqual(gen.status_code, 200, gen.text)
        gresult = gen.json()["result"]
        self.assertEqual(gresult["profile_id"], "gemini-pro-live")
        self.assertEqual(len(gresult["candidates"]), 2)
        cand = gresult["candidates"][0]
        self.assertEqual(cand["display_name"], "Nadia Kowalski")
        self.assertIn("Analytical", cand["personality_traits"])
        self.assertIn("3D Graphics", cand["skills"])

        # 3) Customize candidate attributes (name, traits, skills, sprite, opening)
        patch = self.client.patch(
            f"/api/v1/recruiting/candidates/{cand['id']}",
            headers=self.hdr,
            json={
                "payload": {
                    "display_name": "Nadia Vance-Kowalski",
                    "headline": "Principal 3D HQ Architect",
                    "personality_traits": ["Visionary", "Calm", "Mentor", "Rigorous"],
                    "skills": ["3D Engine", "FastAPI", "WebGL", "Security"],
                    "sprite": {
                        "sprite_set": "engineering",
                        "body": "square",
                        "palette": "cosmic",
                        "accessories": {"eyewear": "visor", "badge": "architect"},
                    },
                    "target_department_id": "engineering",
                    "target_position_id": "engineering:Software Architect",
                    "assign_as_head": True,
                }
            },
        )
        self.assertEqual(patch.status_code, 200, patch.text)
        updated = patch.json()["result"]["candidate"]
        self.assertEqual(updated["display_name"], "Nadia Vance-Kowalski")
        self.assertEqual(updated["sprite"]["palette"], "cosmic")
        self.assertEqual(updated["sprite"]["accessories"]["eyewear"], "visor")

        # 4) Hire customized candidate into opening -> appears immediately in HQ room & worker card
        hired = self.client.post(
            f"/api/v1/recruiting/candidates/{cand['id']}/hire",
            headers=self.hdr,
            json={"payload": {}},
        )
        self.assertEqual(hired.status_code, 200, hired.text)
        hres = hired.json()["result"]
        emp_id = hres["employee_id"]
        room_id = hres["room_id"]
        self.assertIsNotNone(room_id)
        self.assertEqual(hres["worker_card"]["identity"]["display_name"], "Nadia Vance-Kowalski")
        self.assertEqual(hres["worker_card"]["personality_traits"], ["Visionary", "Calm", "Mentor", "Rigorous"])
        self.assertEqual(hres["worker_card"]["custom_skills"], ["3D Engine", "FastAPI", "WebGL", "Security"])
        self.assertEqual(hres["worker_card"]["sprite"]["palette"], "cosmic")

        # Confirm employee appears in zoomed room detail
        rdet = self.client.get(f"/api/v1/headquarters/rooms/{room_id}", headers=self.hdr)
        self.assertEqual(rdet.status_code, 200)
        staff_ids = [s["id"] for s in rdet.json()["staff"]]
        self.assertIn(emp_id, staff_ids)

        # 5) Direct 3D employee interaction calls live AI model & persists transcript
        chat = self.client.post(
            f"/api/v1/employees/{emp_id}/interact",
            headers=self.hdr,
            json={"payload": {"message": "Give me a quick status on the 3D campus upgrade."}},
        )
        self.assertEqual(chat.status_code, 200, chat.text)
        cres = chat.json()["result"]
        self.assertIn("3D engine upgrade", cres["reply"])
        self.assertEqual(cres["employee_id"], emp_id)
        self.assertGreaterEqual(cres["cost_cents"], 50)

        # Persisted transcript visible on /interactions and /rooms/{id}
        hist = self.client.get(f"/api/v1/employees/{emp_id}/interactions", headers=self.hdr)
        self.assertEqual(hist.status_code, 200)
        self.assertEqual(len(hist.json()["interactions"]), 1)

        # Read-only session cannot generate, hire, or send directives
        self.assertEqual(
            self.client.post(
                "/api/v1/recruiting/generate-candidates",
                headers=self.ro_hdr,
                json={"payload": {"count": 1}},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                f"/api/v1/employees/{emp_id}/interact",
                headers=self.ro_hdr,
                json={"payload": {"message": "hi"}},
            ).status_code,
            403,
        )

    def test_dollar_spend_limit_enforced_fail_closed_per_api_connection(self):
        # 50 cents per 1k tokens, $0.50 dollar limit -> 1st call spends $0.50, 2nd call MUST fail closed 403!
        self._connect_live_gemini(spend_limit_usd=0.50, cents_per_1k=50)

        # Update spend limit via dedicated endpoint to verify USD string parsing
        set_lim = self.client.post(
            "/api/v1/model-profiles/gemini-pro-live/spend-limit",
            headers=self.hdr,
            json={"payload": {"spend_limit_usd": "$0.50"}},
        )
        self.assertEqual(set_lim.status_code, 200, set_lim.text)
        self.assertEqual(set_lim.json()["result"]["profile"]["spend_limit_cents"], 50)
        self.assertEqual(set_lim.json()["result"]["profile"]["spend_limit_usd"], 0.5)

        # 1st call succeeds and bills 50 cents ($0.50)
        gen1 = self.client.post(
            "/api/v1/recruiting/generate-candidates",
            headers=self.hdr,
            json={"payload": {"count": 1, "profile_id": "gemini-pro-live"}},
        )
        self.assertEqual(gen1.status_code, 200, gen1.text)
        self.assertEqual(gen1.json()["result"]["cost_cents"], 50)

        # Telemetry accurately reports spend_limit_exceeded = True
        usage = self.client.get("/api/v1/model-usage", headers=self.hdr).json()
        row = next(p for p in usage["by_profile"] if p["profile_id"] == "gemini-pro-live")
        self.assertEqual(row["cost_cents"], 50)
        self.assertEqual(row["spend_limit_cents"], 50)
        self.assertTrue(row["spend_limit_exceeded"])
        self.assertEqual(row["spend_remaining_cents"], 0)

        # 2nd call fails closed 403 because dollar limit is reached
        gen2 = self.client.post(
            "/api/v1/recruiting/generate-candidates",
            headers=self.hdr,
            json={"payload": {"count": 1, "profile_id": "gemini-pro-live"}},
        )
        self.assertEqual(gen2.status_code, 403)
        self.assertIn("usage limit", gen2.text.lower())

        # Raising the dollar limit to $5.00 immediately unlocks calls again
        raise_lim = self.client.post(
            "/api/v1/model-profiles/gemini-pro-live/spend-limit",
            headers=self.hdr,
            json={"payload": {"spend_limit_usd": 5.0}},
        )
        self.assertEqual(raise_lim.status_code, 200)
        self.assertEqual(raise_lim.json()["result"]["profile"]["spend_limit_cents"], 500)

        gen3 = self.client.post(
            "/api/v1/recruiting/generate-candidates",
            headers=self.hdr,
            json={"payload": {"count": 1, "profile_id": "gemini-pro-live"}},
        )
        self.assertEqual(gen3.status_code, 200, gen3.text)

    def test_recruiting_prefers_stable_models_and_fails_over_on_429_without_500(self):
        # Register a preview model, a stable primary model, and a stable fallback model
        os.environ["GEMINI_API_KEY"] = "test-gemini-key-failover"
        profiles_to_add = [
            ("google-gemini-3-pro", "gemini-3.1-pro-preview"),
            ("google-gemini", "gemini-2.5-pro"),
            ("google-gemini-flash", "gemini-2.5-flash"),
        ]
        for pid, model_name in profiles_to_add:
            res = self.client.post(
                "/api/v1/model-profiles",
                headers=self.hdr,
                json={
                    "payload": {
                        "id": pid,
                        "provider": "gemini",
                        "model": model_name,
                        "base_url": self.mock_gemini.base_url,
                        "credential_ref": "GEMINI_API_KEY",
                        "enabled": True,
                        "capabilities": ["planning", "chat"],
                        "allowed_data": ["public", "internal"],
                    }
                },
            )
            self.assertEqual(res.status_code, 200, res.text)

        # 1) Stable production model (gemini-2.5-pro) MUST rank ahead of preview model (gemini-3.1-pro-preview)
        openings = self.client.get("/api/v1/recruiting/openings", headers=self.hdr)
        self.assertEqual(openings.status_code, 200)
        odata = openings.json()
        self.assertEqual(odata["best_model"]["profile_id"], "google-gemini")
        ranked_ids = [m["profile_id"] for m in odata["available_models"]]
        self.assertLess(ranked_ids.index("google-gemini"), ranked_ids.index("google-gemini-3-pro"))
        self.assertLess(ranked_ids.index("google-gemini-flash"), ranked_ids.index("google-gemini-3-pro"))

        # 2) Simulate HTTP 429 quota exhaustion on primary model -> automatic failover to gemini-2.5-flash succeeds 200!
        self.mock_gemini.fail_models = {"gemini-2.5-pro": 429}
        gen = self.client.post(
            "/api/v1/recruiting/generate-candidates",
            headers=self.hdr,
            json={"payload": {"count": 2}},
        )
        self.assertEqual(gen.status_code, 200, gen.text)
        res = gen.json()["result"]
        self.assertEqual(res["profile_id"], "google-gemini-flash")
        self.assertEqual(len(res["candidates"]), 2)
        self.assertEqual(len(res["failover_attempts"]), 1)
        self.assertEqual(res["failover_attempts"][0]["status"], 429)

        # 2b) Simulate HTTP 404 (LookupError retired model) on primary model -> automatic failover succeeds 200!
        self.mock_gemini.fail_models = {"gemini-2.5-pro": 404}
        gen404 = self.client.post(
            "/api/v1/recruiting/generate-candidates",
            headers=self.hdr,
            json={"payload": {"count": 1}},
        )
        self.assertEqual(gen404.status_code, 200, gen404.text)
        res404 = gen404.json()["result"]
        self.assertEqual(res404["profile_id"], "google-gemini-flash")
        self.assertEqual(res404["failover_attempts"][0]["status"], 404)

        # 3) Simulate ALL models returning 429 -> structured HTTP 429 (NEVER HTTP 500)
        self.mock_gemini.fail_models = {
            "gemini-2.5-pro": 429,
            "gemini-2.5-flash": 429,
            "gemini-3.1-pro-preview": 429,
        }
        gen_fail = self.client.post(
            "/api/v1/recruiting/generate-candidates",
            headers=self.hdr,
            json={"payload": {"count": 1}},
        )
        self.assertEqual(gen_fail.status_code, 429, gen_fail.text)
        self.assertIn("failed to generate candidates", gen_fail.text.lower())

    def test_desk_sitemap_footer_at_bottom_and_pwa_manifest(self):
        page = self.client.get("/desk")
        self.assertEqual(page.status_code, 200)
        html = page.text
        self.assertIn('class="rail sitemap-footer" id="sidebar"', html)
        self.assertGreater(html.index('id="sidebar"'), html.index("</main>"))
        self.assertIn('rel="manifest" href="/desk-manifest.webmanifest"', html)
        self.assertIn('name="apple-mobile-web-app-capable" content="yes"', html)
        self.assertIn('viewport-fit=cover', html)

        manifest = self.client.get("/desk-manifest.webmanifest")
        self.assertEqual(manifest.status_code, 200)
        mjson = manifest.json()
        self.assertEqual(mjson["display"], "standalone")
        self.assertEqual(mjson["start_url"], "/desk")
        icon_sizes = {(ic.get("sizes"), ic.get("type")) for ic in mjson.get("icons", [])}
        self.assertIn(("192x192", "image/png"), icon_sizes)
        self.assertIn(("512x512", "image/png"), icon_sizes)

        ati = self.client.get("/apple-touch-icon.png")
        self.assertEqual(ati.status_code, 200)
        self.assertEqual(ati.headers["content-type"], "image/png")
        self.assertTrue(ati.content.startswith(b"\x89PNG\r\n\x1a\n"))

        icon192 = self.client.get("/static/icons/icon-192.png")
        self.assertEqual(icon192.status_code, 200)
        self.assertTrue(icon192.content.startswith(b"\x89PNG\r\n\x1a\n"))


if __name__ == "__main__":
    unittest.main()
