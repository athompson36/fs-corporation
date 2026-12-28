"""Tests for AI Room & Department Architect Chat Agent, Auto-Hire, and Human Employees (v0.4.6, ADR-095)."""
from __future__ import annotations

import http.server
import json
import os
import socketserver
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from company.core import Company
from company.custom_worker import create_custom_worker, export_worker_markdown
from company.service import create_app
from scripts.provision_human_leaders import provision_human_leaders


class _MockGeminiArchitectServer:
    """Loopback mock Gemini v1beta server returning structured room/department + ideal employees JSON."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        parent = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length).decode("utf-8", errors="replace")
                body = json.loads(raw or "{}")
                parent.calls.append({"path": self.path, "body": body})

                reply_payload = {
                    "reply": "I drafted the Spatial Audio Lab with acoustic calibration rules, operational context, measurable goals, and 3 ideal employees ready to auto-hire across the new lab and Engineering.",
                    "department_draft": {
                        "id": "spatial-audio-lab",
                        "name": "Spatial Audio Lab",
                        "head_title": "Director of Spatial Audio",
                        "mission": "Build deterministic low-latency spatial audio engines and room calibration workflows.",
                        "room_type": "media-studio",
                        "accent_color": "#5eead4",
                        "context": "Owns ambisonic DSP graphs, impulse-response verification, and cross-department handoffs to Engineering and Quality Control.",
                        "rules": [
                            "Every DSP filter change must include a deterministic impulse-response benchmark.",
                            "Keep audio callback paths strictly lock-free and allocation-free.",
                            "All release candidates require independent Quality Control verification.",
                        ],
                        "goals": [
                            "Maintain sub-4ms end-to-end processing latency at 48 kHz",
                            "Achieve 100% automated regression pass rate on spatial test beds",
                            "Deliver calibrated binaural presets for desktop and mobile companions",
                        ],
                        "starter_positions": ["Principal DSP Engineer", "Acoustic QA Specialist"],
                        "room_label": "Spatial Audio Lab",
                        "room_size": "2x1",
                        "room_capacity": 4,
                    },
                    "ideal_employees": [
                        {
                            "display_name": "Elena Kowalski",
                            "title": "Director of Spatial Audio",
                            "department_id": "spatial-audio-lab",
                            "assign_as_head": True,
                            "employee_type": "ai",
                            "seniority": "executive",
                            "headline": "Spatial DSP architect specializing in low-latency acoustic systems",
                            "background": "Led multi-channel rendering teams for live concert and studio platforms across 12 years.",
                            "viewpoint": "Measure phase and latency before trusting intuition.",
                            "growth_focus": "Cross-department hardware calibration standards",
                            "communication_style": "Crisp and evidence-first",
                            "work_style": "Rigorous and collaborative",
                            "personality_traits": ["Analytical", "Calm", "Detail-oriented"],
                            "skills": ["Ambisonics", "Real-Time DSP", "Acoustic Measurement"],
                            "responsibilities": ["Own spatial audio architecture", "Review DSP deliverables"],
                            "operating_guidelines": ["Verify impulse responses on every PR"],
                            "decision_principles": ["Deterministic audio beats clever heuristics"],
                            "sprite": {"sprite_set": "creative", "body": "smock", "palette": "cosmic", "accessories": {}},
                            "voice": {"register": "female", "pitch": 1.02, "rate": 1.0},
                        },
                        {
                            "display_name": "Devon Takahashi",
                            "title": "Principal DSP Engineer",
                            "department_id": "spatial-audio-lab",
                            "assign_as_head": False,
                            "employee_type": "ai",
                            "seniority": "principal",
                            "headline": "Lock-free C++ & SIMD audio kernel specialist",
                            "background": "Built cross-platform SIMD filter pipelines and deterministic hardware benchmarks.",
                            "viewpoint": "Zero allocations on the audio thread is non-negotiable.",
                            "growth_focus": "Automated fuzz testing for audio graphs",
                            "communication_style": "Concise and technical",
                            "work_style": "Test-driven",
                            "personality_traits": ["Methodical", "Pragmatic", "Focused"],
                            "skills": ["C++20", "SIMD", "Audio Benchmarking"],
                            "responsibilities": ["Implement lock-free DSP kernels"],
                            "operating_guidelines": ["Run latency regression suites before handoff"],
                            "decision_principles": ["Profile before optimizing"],
                            "sprite": {"sprite_set": "engineering", "body": "hoodie", "palette": "aurora", "accessories": {}},
                            "voice": {"register": "male", "pitch": 0.96, "rate": 1.01},
                        },
                        {
                            "display_name": "Priya Sundaram",
                            "title": "Audio Pipeline Integration Engineer",
                            "department_id": "engineering",
                            "assign_as_head": False,
                            "employee_type": "ai",
                            "seniority": "senior",
                            "headline": "Bridges spatial audio SDKs into core product apps",
                            "background": "Integrated cross-platform audio drivers across macOS, Windows, and embedded devices.",
                            "viewpoint": "Clean API boundaries keep labs and product teams fast.",
                            "growth_focus": "Automated cross-OS CI harnesses",
                            "communication_style": "Collaborative and clear",
                            "work_style": "Iterative",
                            "personality_traits": ["Collaborative", "Systematic", "Adaptable"],
                            "skills": ["CoreAudio", "WASAPI", "SDK Integration"],
                            "responsibilities": ["Integrate Spatial Audio Lab SDK into Engineering builds"],
                            "operating_guidelines": ["Coordinate contract updates with Spatial Audio Lab"],
                            "decision_principles": ["Prefer explicit versioned interfaces"],
                            "sprite": {"sprite_set": "engineering", "body": "hoodie", "palette": "cosmic", "accessories": {}},
                            "voice": {"register": "female", "pitch": 1.05, "rate": 1.0},
                        },
                    ],
                }

                resp_obj = {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [{"text": json.dumps(reply_payload)}],
                            },
                            "finishReason": "STOP",
                        }
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 420,
                        "candidatesTokenCount": 380,
                        "totalTokenCount": 800,
                    },
                }
                raw_out = json.dumps(resp_obj).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw_out)))
                self.end_headers()
                self.wfile.write(raw_out)

        self._httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
        self.port = self._httpd.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}/v1beta"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def close(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()


class OrgArchitectAndHumanEmployeeTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self._tmp.name)
        self.db_path = str(self.data_dir / "company.db")
        self.company = Company(self.db_path)
        self.company.data_dir = self.data_dir
        self.company.register_identity("human-ceo", "owner", "owner-tok", ["*"])
        self.company.register_identity(
            "ro-viewer", "service", "ro-tok", ["company.read", "organization.read"]
        )
        self.company.bootstrap_starter_workspace("human-ceo")
        self.app = create_app(self.company)
        self.client = TestClient(self.app)
        self.owner_hdr = {"Authorization": "Bearer owner-tok"}
        self.ro_hdr = {"Authorization": "Bearer ro-tok"}
        self.mock_gemini = _MockGeminiArchitectServer()

    def tearDown(self):
        self.mock_gemini.close()
        self.company.close()
        self._tmp.cleanup()

    def _enable_mock_gemini_env(self):
        return patch.dict(
            os.environ,
            {
                "GEMINI_API_KEY": "test-gemini-architect-key",
                "GEMINI_BASE_URL": self.mock_gemini.base_url,
            },
            clear=False,
        )

    def test_architect_chat_fails_closed_without_ai_key_and_enforces_scope(self):
        clean_env = {k: v for k, v in os.environ.items() if "API_KEY" not in k and k != "MODEL_PROVIDER_API_KEY"}
        with patch.dict(os.environ, clean_env, clear=True):
            # Read-only caller blocked by organization.write scope
            ro_res = self.client.post(
                "/api/v1/org/architect/chat",
                headers=self.ro_hdr,
                json={"payload": {"message": "Design a QA lab"}},
            )
            self.assertEqual(ro_res.status_code, 403)

            # Owner without connected AI fails closed (403)
            no_key = self.client.post(
                "/api/v1/org/architect/chat",
                headers=self.owner_hdr,
                json={"payload": {"message": "Design a QA lab"}},
            )
            self.assertEqual(no_key.status_code, 403)
            self.assertIn("AI", no_key.json()["detail"])

    def test_architect_chat_drafts_rules_context_goals_and_auto_hires_employees(self):
        with self._enable_mock_gemini_env():
            self.company.upsert_model_profile(
                "human-ceo",
                "google-gemini-test",
                {
                    "provider": "gemini",
                    "model": "gemini-3.8-flash",
                    "credential_ref": "GEMINI_API_KEY",
                    "base_url": self.mock_gemini.base_url,
                    "cost_per_1k_tokens": 1,
                    "max_tokens": 4096,
                    "enabled": True,
                },
            )

            chat_res = self.client.post(
                "/api/v1/org/architect/chat",
                headers=self.owner_hdr,
                json={
                    "payload": {
                        "message": "Build a Spatial Audio Lab with latency rules, context, Q1 goals, and 3 ideal employees.",
                        "mode": "full",
                        "desired_employee_count": 3,
                        "profile_id": "google-gemini-test",
                    }
                },
            )
            self.assertEqual(chat_res.status_code, 200, chat_res.text)
            chat_data = chat_res.json()["result"]
            draft = chat_data["department_draft"]
            self.assertEqual(draft["id"], "spatial-audio-lab")
            self.assertEqual(draft["name"], "Spatial Audio Lab")
            self.assertGreaterEqual(len(draft["rules"]), 3)
            self.assertGreaterEqual(len(draft["goals"]), 3)
            self.assertIn("ambisonic", draft["context"].lower())
            self.assertEqual(len(chat_data["ideal_employees"]), 3)
            self.assertEqual(chat_data["ideal_employees"][0]["department_id"], "spatial-audio-lab")
            self.assertEqual(chat_data["ideal_employees"][2]["department_id"], "engineering")

            # Apply the draft: create department, auto-place room on HQ floorplan, and auto-hire all 3 ideal employees!
            apply_hdr = {**self.owner_hdr, "Idempotency-Key": "arch-apply-spatial-1"}
            apply_res = self.client.post(
                "/api/v1/org/architect/apply",
                headers=apply_hdr,
                json={
                    "payload": {
                        "department_action": "create",
                        "department_draft": draft,
                        "place_room": True,
                        "employees": chat_data["ideal_employees"],
                        "auto_hire": True,
                    }
                },
            )
            self.assertEqual(apply_res.status_code, 200, apply_res.text)
            applied = apply_res.json()["result"]
            self.assertTrue(applied["department_created"])
            self.assertEqual(applied["department"]["id"], "spatial-audio-lab")
            self.assertEqual(len(applied["department"]["rules"]), 3)
            self.assertEqual(len(applied["department"]["goals"]), 3)
            self.assertIsNotNone(applied["room"])
            self.assertEqual(applied["room"]["department_id"], "spatial-audio-lab")
            self.assertEqual(applied["hired_count"], 3)

            # Verify idempotent replay does not duplicate hires
            replay = self.client.post(
                "/api/v1/org/architect/apply",
                headers=apply_hdr,
                json={
                    "payload": {
                        "department_action": "create",
                        "department_draft": draft,
                        "place_room": True,
                        "employees": chat_data["ideal_employees"],
                        "auto_hire": True,
                    }
                },
            )
            self.assertEqual(replay.status_code, 200)
            self.assertEqual(replay.json()["result"]["hired_count"], 3)

            # Verify department head appointed & cross-department employee hired to engineering
            org = self.client.get("/api/v1/org", headers=self.owner_hdr).json()
            lab_dept = next(d for d in org["departments"] if d["id"] == "spatial-audio-lab")
            self.assertEqual(lab_dept["context"], draft["context"])
            self.assertEqual(lab_dept["rules"], draft["rules"])
            self.assertEqual(lab_dept["goals"], draft["goals"])
            self.assertIsNotNone(lab_dept["seat"]["principal_id"])

            roster = self.client.get("/api/v1/hr/development", headers=self.owner_hdr).json()["employees"]
            by_name = {e["display_name"]: e for e in roster}
            self.assertIn("Elena Kowalski", by_name)
            self.assertIn("Devon Takahashi", by_name)
            self.assertIn("Priya Sundaram", by_name)
            self.assertTrue(by_name["Priya Sundaram"]["position_id"].startswith("engineering:"))
            self.assertEqual(lab_dept["seat"]["principal_id"], by_name["Elena Kowalski"]["id"])

    def test_human_employees_provisioning_and_full_lifecycle(self):
        # Provision the 3 human leaders idempotently
        first = provision_human_leaders(self.company, actor="human-ceo")
        self.assertEqual(len(first), 3)
        self.assertTrue(all(x["created"] for x in first))
        self.assertTrue(all(x["employee_type"] == "human" and x["is_human"] for x in first))

        # Re-running is idempotent
        second = provision_human_leaders(self.company, actor="human-ceo")
        self.assertTrue(all(not x["created"] for x in second))

        # Verify exact roles, human flags, and leadership seats
        org = self.client.get("/api/v1/org", headers=self.owner_hdr).json()
        depts = {d["id"]: d for d in org["departments"]}
        self.assertEqual(depts["executive"]["seat"]["principal_id"], "human-andrew")
        self.assertEqual(depts["art"]["seat"]["principal_id"], "human-jeff")
        self.assertEqual(depts["art"]["head_title"], "Director of User Experience and Design")
        self.assertEqual(depts["finance"]["seat"]["principal_id"], "human-branden")

        # Verify human flags propagate to development roster, worker_card, HQ rooms, and .md export
        roster = self.client.get("/api/v1/hr/development", headers=self.owner_hdr).json()["employees"]
        humans = {e["id"]: e for e in roster if e.get("is_human")}
        self.assertEqual(set(humans.keys()), {"human-andrew", "human-jeff", "human-branden"})
        self.assertEqual(humans["human-andrew"]["position_id"], "executive:CEO")
        self.assertEqual(humans["human-jeff"]["position_id"], "art:Director of User Experience and Design")
        self.assertEqual(humans["human-branden"]["position_id"], "finance:CFO")

        card = self.client.get("/api/v1/workers/human-jeff/card", headers=self.owner_hdr).json()
        self.assertEqual(card["employee_type"], "human")
        self.assertTrue(card["is_human"])

        # Editing attributes later works via PATCH /api/v1/workers/{id}/profile
        patch_res = self.client.patch(
            "/api/v1/workers/human-jeff/profile",
            headers=self.owner_hdr,
            json={
                "payload": {
                    "headline": "Design systems & human ergonomics lead",
                    "personality_traits": ["Detail-oriented", "Empathetic"],
                    "skills": ["UX Research", "Interaction Design"],
                    "employee_type": "human",
                }
            },
        )
        self.assertEqual(patch_res.status_code, 200, patch_res.text)
        updated_card = self.client.get("/api/v1/workers/human-jeff/card", headers=self.owner_hdr).json()
        self.assertEqual(updated_card["identity"]["headline"], "Design systems & human ergonomics lead")
        self.assertTrue(updated_card["is_human"])
        self.assertIn("UX Research", updated_card["custom_skills"])

        # Export & round-trip Markdown blueprint preserves employee_type: human
        md = export_worker_markdown(self.company, "human-branden")
        self.assertIn("employee_type: human", md)
        md_clone = md.replace('id: "human-branden"', 'id: "human-branden-clone"').replace("id: human-branden", "id: human-branden-clone")
        created_clone = create_custom_worker(self.company, "human-ceo", md_clone)
        self.assertEqual(created_clone["worker_card"]["employee_type"], "human")
        self.assertTrue(created_clone["worker_card"]["is_human"])

    def test_desk_serves_org_architect_asset_and_hooks(self):
        desk = self.client.get("/desk")
        self.assertEqual(desk.status_code, 200)
        self.assertIn("/static/hq/org-architect.js", desk.text)

        js = self.client.get("/static/hq/org-architect.js")
        self.assertEqual(js.status_code, 200)
        self.assertIn("FSOrgArchitect", js.text)
        self.assertIn("org/architect/chat", js.text)
        self.assertIn("org/architect/apply", js.text)


if __name__ == "__main__":
    unittest.main()
