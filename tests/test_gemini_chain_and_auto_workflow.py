"""Tests for the full Gemini v1beta API chain and API-gated automatic workforce & workflow generation."""
from __future__ import annotations

import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from company.api_manager_app import ApiManagerBackend
from company.auto_bootstrap import api_connection_status, generate_full_workflow, generate_full_workforce
from company.core import Company
from company.local_secrets import set_local_secret
from company.model_provider import complete, status_summary
from company.service import create_app


class _MockGeminiHandler(http.server.BaseHTTPRequestHandler):
    """Minimal loopback HTTP server implementing Google Gemini v1beta /models and :generateContent."""

    requests_log: list[dict] = []
    block_next: bool = False

    def log_message(self, format, *args):  # pragma: no cover
        return

    def _send_json(self, code: int, payload: dict) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        key = self.headers.get("x-goog-api-key", "")
        self.__class__.requests_log.append({"method": "GET", "path": self.path, "has_key": bool(key)})
        if not key or key == "invalid":
            self._send_json(401, {"error": {"message": "API key not valid."}})
            return
        if "/models" in self.path:
            self._send_json(
                200,
                {
                    "models": [
                        {
                            "name": "models/gemini-2.5-pro",
                            "supportedGenerationMethods": ["generateContent", "countTokens"],
                        },
                        {
                            "name": "models/gemini-2.5-flash",
                            "supportedGenerationMethods": ["generateContent"],
                        },
                        {
                            "name": "models/gemini-3-pro-preview",
                            "supportedGenerationMethods": ["generateContent"],
                        },
                    ]
                },
            )
            return
        self._send_json(404, {"error": {"message": "Not found"}})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or "0")
        raw = self.rfile.read(length) if length else b"{}"
        body = json.loads(raw.decode("utf-8"))
        key = self.headers.get("x-goog-api-key", "")
        self.__class__.requests_log.append(
            {"method": "POST", "path": self.path, "has_key": bool(key), "body": body}
        )
        if not key:
            self._send_json(401, {"error": {"message": "Missing x-goog-api-key"}})
            return
        if self.__class__.block_next:
            self.__class__.block_next = False
            self._send_json(200, {"promptFeedback": {"blockReason": "SAFETY"}, "candidates": []})
            return

        gen_cfg = body.get("generationConfig") or {}
        if gen_cfg.get("responseMimeType") == "application/json":
            plan = {
                "brief": "Gemini-planned cross-functional milestone with architecture, UI polish, and independent QC.",
                "departments": [
                    {"id": "engineering", "budget_cents": 250, "reason": "Core backend & APIs"},
                    {"id": "art", "budget_cents": 150, "reason": "UI & 3D campus polish"},
                ],
                "acceptance_criteria": "All automated tests pass, SHA-256 artifacts archived, and QC passes.",
            }
            text = json.dumps(plan)
        else:
            prompt_text = ""
            for c in body.get("contents") or []:
                for p in c.get("parts") or []:
                    prompt_text += p.get("text", "")
            text = f"# Gemini Deliverable\n\nSynthesized execution plan for request ({len(prompt_text)} chars)."

        self._send_json(
            200,
            {
                "candidates": [
                    {
                        "content": {
                            "role": "model",
                            "parts": [
                                {"text": "internal thought", "thought": True},
                                {"text": text},
                            ],
                        }
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 140,
                    "candidatesTokenCount": 210,
                    "thoughtsTokenCount": 150,
                    "totalTokenCount": 500,
                },
            },
        )


def _clean_env_patch(extra: dict[str, str] | None = None) -> dict[str, str]:
    cleared = {
        "GEMINI_API_KEY": "",
        "GOOGLE_API_KEY": "",
        "OPENAI_API_KEY": "",
        "MODEL_PROVIDER_API_KEY": "",
        "ANTHROPIC_API_KEY": "",
        "OPENROUTER_API_KEY": "",
        "GROQ_API_KEY": "",
        "DEEPSEEK_API_KEY": "",
        "MISTRAL_API_KEY": "",
        "XAI_API_KEY": "",
        "TOGETHER_API_KEY": "",
        "GEMINI_BASE_URL": "",
    }
    if extra:
        cleared.update(extra)
    return cleared


class GeminiChainAndAutoWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockGeminiHandler)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}/v1beta"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self) -> None:
        _MockGeminiHandler.requests_log.clear()
        _MockGeminiHandler.block_next = False
        self.td = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.td.name)

    def tearDown(self) -> None:
        self.td.cleanup()

    def test_gemini_v1beta_chain_thinking_headroom_and_status(self) -> None:
        env = _clean_env_patch(
            {
                "FS_CORP_DATA_DIR": str(self.data_dir),
                "GEMINI_API_KEY": "AIzaSyTestGeminiKey1234567890",
                "GEMINI_BASE_URL": self.base_url,
            }
        )
        with mock.patch.dict(os.environ, env, clear=False):
            st_fast = status_summary(probe=False)
            self.assertTrue(st_fast["configured"])
            self.assertTrue(st_fast["live"])
            self.assertIn("gemini", st_fast["active_providers"])
            self.assertEqual(st_fast["base_url"], self.base_url)

            st_live = status_summary(probe=True)
            self.assertTrue(st_live["gemini"]["live"])
            self.assertEqual(st_live["gemini"]["models_available"], 3)

            # Gemini 3 Pro with thinkingLevel HIGH must raise maxOutputTokens >= 8192 and strip thought parts
            res = complete(
                "google-gemini-3-pro",
                {
                    "provider": "gemini",
                    "model": "gemini-3-pro-preview",
                    "thinking_level": "high",
                    "max_tokens": 512,
                    "cents_per_1k_tokens": 200,
                    "credential_ref": "GEMINI_API_KEY",
                    "response_mime_type": "application/json",
                    "system_instruction": "Return strict JSON.",
                },
                "Plan launch",
            )
            self.assertEqual(res["usage_tokens"], 500)
            self.assertEqual(res["thoughts_tokens"], 150)
            self.assertEqual(res["cost_cents"], 100)  # 500 * 200 // 1000
            self.assertNotIn("internal thought", res["text"])
            parsed = json.loads(res["text"])
            self.assertIn("departments", parsed)

            post_req = [r for r in _MockGeminiHandler.requests_log if r["method"] == "POST"][-1]
            self.assertTrue(post_req["has_key"])
            gen_cfg = post_req["body"]["generationConfig"]
            self.assertEqual(gen_cfg["thinkingConfig"]["thinkingLevel"], "HIGH")
            self.assertGreaterEqual(gen_cfg["maxOutputTokens"], 8192)
            self.assertEqual(gen_cfg["responseMimeType"], "application/json")
            self.assertEqual(post_req["body"]["systemInstruction"]["parts"][0]["text"], "Return strict JSON.")

            # Safety block raises ValueError cleanly
            _MockGeminiHandler.block_next = True
            with self.assertRaises(ValueError) as ctx:
                complete(
                    "google-gemini",
                    {"provider": "gemini", "model": "gemini-2.5-pro", "credential_ref": "GEMINI_API_KEY"},
                    "blocked test",
                )
            self.assertIn("SAFETY", str(ctx.exception))

    def test_verify_model_provider_script_succeeds_with_gemini_only(self) -> None:
        env = {
            **os.environ,
            **_clean_env_patch(
                {
                    "FS_CORP_DATA_DIR": str(self.data_dir),
                    "GEMINI_API_KEY": "AIzaSyVerifyGeminiScript9999",
                    "GEMINI_BASE_URL": self.base_url,
                }
            ),
        }
        proc = subprocess.run(
            [sys.executable, "scripts/verify_model_provider.py"],
            capture_output=True,
            text=True,
            env=env,
            timeout=20,
        )
        self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr} stdout={proc.stdout}")
        data = json.loads(proc.stdout)
        self.assertTrue(data["live"])
        self.assertIn("gemini", data["active_providers"])

    def test_dispatch_recommend_prefers_configured_gemini_over_unconfigured_openai(self) -> None:
        env = _clean_env_patch(
            {
                "FS_CORP_DATA_DIR": str(self.data_dir),
                "GEMINI_BASE_URL": self.base_url,
            }
        )
        with mock.patch.dict(os.environ, env, clear=False):
            set_local_secret(self.data_dir, "GEMINI_API_KEY", "AIzaSyVaultDispatchKey123456")
            c = Company(str(self.data_dir / "company.db"))
            try:
                c.bootstrap_starter_workspace("human-ceo")
                # Seed unconfigured OpenAI profile first, then auto-assign Gemini from vault
                c.seed_default_models("human-ceo")
                c.auto_assign_from_active_keys("human-ceo", overwrite_existing=True)
                c.enroll_project("human-ceo", "gemini-dispatch-proj", "Build customer analytics dashboard", "internal")
                rec = c.recommend_dispatch("human-ceo", "gemini-dispatch-proj", use_live=True)
                self.assertEqual(rec["source"], "live")
                self.assertIn("gemini", rec["brief"].lower())
                self.assertGreaterEqual(len(rec["departments"]), 2)
                # Confirm billed usage was recorded against google-gemini
                billed = c.token_usage_summary()
                self.assertGreater(billed["total_tokens_used"], 0)
            finally:
                c.close()

    def test_auto_workforce_and_workflow_fail_closed_without_api_connection(self) -> None:
        env = _clean_env_patch({"FS_CORP_DATA_DIR": str(self.data_dir)})
        with mock.patch.dict(os.environ, env, clear=False):
            c = Company(str(self.data_dir / "company.db"))
            try:
                c.bootstrap_starter_workspace("human-ceo")
                c.register_identity("human-ceo", "owner", "owner-tok")
                client = TestClient(create_app(c))
                hdr = {"Authorization": "Bearer owner-tok"}

                st = client.get("/api/v1/company/api-connection", headers=hdr)
                self.assertEqual(st.status_code, 200)
                self.assertFalse(st.json()["connected"])

                wf_res = client.post(
                    "/api/v1/company/auto-generate-workforce",
                    headers={**hdr, "Idempotency-Key": "fail-closed-wf-1"},
                    json={"payload": {}},
                )
                self.assertEqual(wf_res.status_code, 403)

                flow_res = client.post(
                    "/api/v1/company/auto-generate-workflow",
                    headers={**hdr, "Idempotency-Key": "fail-closed-flow-1"},
                    json={"payload": {"goal": "Should fail closed"}},
                )
                self.assertEqual(flow_res.status_code, 403)
            finally:
                c.close()

    def test_auto_workforce_and_full_gemini_workflow_end_to_end_via_http(self) -> None:
        env = _clean_env_patch(
            {
                "FS_CORP_DATA_DIR": str(self.data_dir),
                "GEMINI_BASE_URL": self.base_url,
            }
        )
        with mock.patch.dict(os.environ, env, clear=False):
            # Save GEMINI_API_KEY in the API Manager 0600 local vault (zero env export needed!)
            set_local_secret(self.data_dir, "GEMINI_API_KEY", "AIzaSyVaultEndToEndGeminiKey99")

            c = Company(str(self.data_dir / "company.db"))
            try:
                c.bootstrap_starter_workspace("human-ceo")
                c.register_identity("human-ceo", "owner", "owner-tok")
                client = TestClient(create_app(c))
                hdr = {"Authorization": "Bearer owner-tok"}

                # 1. API connection detected automatically from API Manager vault
                st = client.get("/api/v1/company/api-connection", headers=hdr)
                self.assertEqual(st.status_code, 200)
                body = st.json()
                self.assertTrue(body["connected"])
                self.assertIn("gemini", body["providers"])

                # 2. Auto-generate full 14-department workforce
                wf = client.post(
                    "/api/v1/company/auto-generate-workforce",
                    headers={**hdr, "Idempotency-Key": "gen-wf-1"},
                    json={"payload": {"include_dormant": True}},
                )
                self.assertEqual(wf.status_code, 200, wf.text)
                wf_data = wf.json()["result"]
                self.assertTrue(wf_data["ok"])
                self.assertEqual(wf_data["total_employees"], 16)
                self.assertEqual(wf_data["appointed_heads_count"], 14)
                self.assertEqual(wf_data["sprites_assigned_count"], 16)
                self.assertIn("gemini", (wf_data["primary_profile_id"] or ""))

                # Idempotent second run hires 0 duplicates
                wf2 = client.post(
                    "/api/v1/company/auto-generate-workforce",
                    headers={**hdr, "Idempotency-Key": "gen-wf-2"},
                    json={"payload": {"include_dormant": True}},
                )
                self.assertEqual(wf2.status_code, 200)
                self.assertEqual(wf2.json()["result"]["hired_count"], 0)
                self.assertEqual(wf2.json()["result"]["total_employees"], 16)

                # 3. Generate complete software workflow using live Gemini mock endpoint
                flow = client.post(
                    "/api/v1/company/auto-generate-workflow",
                    headers={**hdr, "Idempotency-Key": "gen-flow-sw-1"},
                    json={
                        "payload": {
                            "goal": "Ship v2 real-time telemetry studio with 3D widgets and QC suite",
                            "domain": "software",
                            "use_live_model": True,
                        }
                    },
                )
                self.assertEqual(flow.status_code, 200, flow.text)
                fdata = flow.json()["result"]
                self.assertTrue(fdata["ok"])
                self.assertEqual(fdata["recommend_source"], "live")
                self.assertFalse(fdata["hardware_skill_gated"])
                self.assertGreaterEqual(len(fdata["dispatches"]), 2)
                self.assertIsNotNone(fdata["cross_dept_request"])
                self.assertGreaterEqual(len(fdata["tasks"]), 2)
                self.assertEqual(fdata["live_calls_succeeded"], len(fdata["tasks"]))
                self.assertGreater(fdata["total_usage_tokens"], 0)
                self.assertEqual(len(fdata["qc_inspections"]), len(fdata["tasks"]))
                self.assertTrue(all(q["verdict"] == "pass" for q in fdata["qc_inspections"]))

                # Verify /api/v1/model/status and /api/v1/model-usage reflect real Gemini billing
                ms = client.get("/api/v1/model/status?probe=true", headers=hdr).json()
                self.assertTrue(ms["live"])
                self.assertIn("gemini", ms["active_providers"])
                usage = client.get("/api/v1/model-usage", headers=hdr).json()
                self.assertGreater(usage["total_tokens_used"], 0)

                # 4. Generate hardware workflow — must strictly honor ESP32 hardware skill gate
                hw_flow = client.post(
                    "/api/v1/company/auto-generate-workflow",
                    headers={**hdr, "Idempotency-Key": "gen-flow-hw-1"},
                    json={
                        "payload": {
                            "goal": "ESP32 environmental sensor node",
                            "domain": "hardware",
                            "platform": "esp32",
                            "use_live_model": True,
                        }
                    },
                )
                self.assertEqual(hw_flow.status_code, 200, hw_flow.text)
                hw_data = hw_flow.json()["result"]
                self.assertTrue(hw_data["ok"])
                self.assertTrue(hw_data["hardware_skill_gated"])
                self.assertEqual(len(hw_data["tasks"]), 0)
            finally:
                c.close()

    def test_api_manager_backend_generate_workforce_direct_mode(self) -> None:
        env = _clean_env_patch({"FS_CORP_DATA_DIR": str(self.data_dir)})
        with mock.patch.dict(os.environ, env, clear=False):
            backend = ApiManagerBackend(data_dir=self.data_dir)
            try:
                # Fails closed before key is added
                self.assertFalse(backend.api_connection_status()["connected"])
                with self.assertRaises(PermissionError):
                    backend.generate_workforce()

                # Save Gemini key -> workforce generation succeeds immediately
                backend.save_api_key("GEMINI_API_KEY", "AIzaSyApiManagerDirectKey0001")
                self.assertTrue(backend.api_connection_status()["connected"])
                res = backend.generate_workforce()
                self.assertTrue(res["ok"])
                self.assertEqual(res["total_employees"], 16)
                self.assertIn("gemini", res["primary_profile_id"])
            finally:
                backend.close()

    def test_isolated_worker_invokes_gemini_through_parent_gateway(self) -> None:
        env = _clean_env_patch(
            {
                "FS_CORP_DATA_DIR": str(self.data_dir),
                "GEMINI_API_KEY": "AIzaSyWorkerGatewayGeminiKey77",
                "GEMINI_BASE_URL": self.base_url,
            }
        )
        with mock.patch.dict(os.environ, env, clear=False):
            c = Company(str(self.data_dir / "company.db"))
            try:
                c.bootstrap_starter_workspace("human-ceo")
                c.auto_assign_from_active_keys("human-ceo", overwrite_existing=True)
                c.enroll_project("human-ceo", "wk-gemini", "Worker Gemini test", "internal")
                # Grant head scope for wk-gemini
                p = c.policy()
                p2 = {
                    **p,
                    "version": p["version"] + 1,
                    "grants": {
                        **(p.get("grants") or {}),
                        "head": {
                            "actions": ["draft"],
                            "projects": ["wk-gemini"],
                            "budget_cents": 1000,
                            "per_action_cents": 500,
                            "expires_at": "2099-01-01T00:00:00+00:00",
                            "requires_approval": [],
                        },
                    },
                }
                pid = c.propose_policy("human-ceo", p2, "Grant wk-gemini")
                c.approve_policy("human-ceo", pid)
                c.queue_task("head", "wk-gemini", "draft", 100, "wk-task-1")

                # Execute isolated subprocess worker — verify worker receives model_profile_id & executes via parent gateway
                from company.dispatch_recommend import model_registry_for_dispatch
                from company.worker import run_isolated_work

                registry = model_registry_for_dispatch(c)
                calls: list[dict] = []

                def fake_gateway(op, **args):
                    calls.append({"op": op, "args": args})
                    if op == "gateway_check":
                        return {"allow": True, "policy_version": c.policy()["version"]}
                    if op == "invoke_model":
                        return c.invoke_model(args["profile_id"], args["prompt"], args["registry"])
                    if op == "store_artifact":
                        return c.store_artifact(
                            args["producer"], args["task_id"], args["project"], args["content"], args["root"]
                        )
                    if op == "execute_mock":
                        return c.execute_mock(**args)
                    raise ValueError(op)

                scratch = self.data_dir / "scratch"
                scratch.mkdir()
                out = run_isolated_work(
                    {
                        "task_id": "wk-task-1",
                        "payload": {
                            "actor": "head",
                            "project": "wk-gemini",
                            "action": "draft",
                            "cost": 100,
                            "model_profile_id": "google-gemini",
                            "model_registry": registry,
                        },
                    },
                    scratch,
                    fake_gateway,
                )
                self.assertEqual(out["type"], "done", out)
                self.assertEqual(out["adapter"]["provider"], "gemini")
                self.assertEqual(out["adapter"]["usage_tokens"], 500)
                self.assertTrue(any(x["op"] == "invoke_model" for x in calls))
                self.assertTrue((scratch / "wk-task-1.txt").is_file())
            finally:
                c.close()


if __name__ == "__main__":
    unittest.main()
