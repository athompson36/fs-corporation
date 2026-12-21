"""Tests for thinking levels, token budget/usage tracking, and the native API Manager app."""
from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from company.api_manager_app import ApiManagerBackend, format_tokens, main as api_manager_main
from company.desktop_launcher import ManagedServer, select_port
from company.local_secrets import (
    delete_local_secret,
    list_api_key_inventory,
    secrets_file_path,
    set_local_secret,
)
from company.model_provider import complete, credential_is_configured, list_provider_models
from tests.env_guard import AmbientEnvIsolatedTestCase
from tests.test_api import owner_client

ROOT = Path(__file__).resolve().parents[1]


class ApiManagerAndTokenBudgetTests(AmbientEnvIsolatedTestCase):
    def setUp(self):
        super().setUp()
        self.c, self.client = owner_client()
        self.addCleanup(self.c.close)
        self.c.seed_catalog(ROOT / "config" / "departments.json")
        self.h = {"Authorization": "Bearer owner-token"}

    @patch("company.model_provider.httpx.Client")
    def test_thinking_level_wire_payloads_across_providers(self, client_cls):
        post = client_cls.return_value.__enter__.return_value.post
        resp = post.return_value
        resp.status_code = 200
        resp.raise_for_status = lambda: None

        # OpenAI: sends reasoning_effort when thinking_level != off
        resp.json.return_value = {"choices": [{"message": {"content": "o3 ok"}}], "usage": {"total_tokens": 120}}
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-oa"}, clear=False):
            out = complete(
                "oa",
                {"provider": "openai", "model": "o3-mini", "credential_ref": "OPENAI_API_KEY", "thinking_level": "high"},
                "solve",
            )
        self.assertEqual(out["thinking_level"], "high")
        self.assertEqual(post.call_args.kwargs["json"]["reasoning_effort"], "high")

        # Anthropic: sends thinking.budget_tokens and bumps max_tokens above budget
        resp.json.return_value = {"content": [{"type": "text", "text": "claude ok"}], "usage": {"input_tokens": 50, "output_tokens": 90}}
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-ant-test"}, clear=False):
            out = complete(
                "cl",
                {"provider": "anthropic", "model": "claude-sonnet-4-20250514", "thinking_level": "high", "max_tokens": 512},
                "solve",
            )
        self.assertEqual(out["thinking_level"], "high")
        sent_anth = post.call_args.kwargs["json"]
        self.assertEqual(sent_anth["thinking"], {"type": "enabled", "budget_tokens": 10240})
        self.assertGreater(sent_anth["max_tokens"], 10240)

        # Anthropic Claude 4.6+ / 5+: uses adaptive thinking + output_config.effort
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-ant-test"}, clear=False):
            out5 = complete(
                "cl5",
                {"provider": "anthropic", "model": "claude-sonnet-5-6", "thinking_level": "medium", "max_tokens": 512},
                "solve",
            )
        self.assertEqual(out5["thinking_level"], "medium")
        sent_anth5 = post.call_args.kwargs["json"]
        self.assertEqual(sent_anth5["thinking"], {"type": "adaptive"})
        self.assertEqual(sent_anth5["output_config"], {"effort": "medium"})
        self.assertGreaterEqual(sent_anth5["max_tokens"], 2048)

        # Gemini: sends generationConfig.thinkingConfig.thinkingBudget
        resp.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "gem ok"}]}}],
            "usageMetadata": {"totalTokenCount": 300},
        }
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-gem"}, clear=False):
            out = complete(
                "gem",
                {"provider": "gemini", "model": "gemini-2.5-pro", "thinking_level": "max"},
                "solve",
            )
        self.assertEqual(out["thinking_level"], "max")
        self.assertEqual(
            post.call_args.kwargs["json"]["generationConfig"]["thinkingConfig"]["thinkingBudget"],
            24576,
        )

    @patch("company.model_provider.complete")
    def test_token_budget_tracking_and_fail_closed_enforcement(self, mock_complete):
        # Create profile with per-profile budget of 1000 tokens
        created = self.client.post(
            "/api/v1/model-profiles",
            json={"payload": {
                "id": "claude-think",
                "provider": "anthropic",
                "model": "claude-sonnet-4-20250514",
                "credential_ref": "ANTHROPIC_API_KEY",
                "thinking_level": "medium",
                "token_budget": 1000,
                "cents_per_1k_tokens": 5,
                "enabled": True,
            }},
            headers={**self.h, "Idempotency-Key": "p-think-1"},
        )
        self.assertEqual(created.status_code, 200, created.text)
        self.assertEqual(created.json()["result"]["profile"]["thinking_level"], "medium")
        self.assertEqual(created.json()["result"]["profile"]["token_budget"], 1000)

        # Quick-switch thinking level via dedicated endpoint
        sw = self.client.post(
            "/api/v1/model-profiles/claude-think/thinking",
            json={"payload": {"thinking_level": "max"}},
            headers={**self.h, "Idempotency-Key": "p-think-sw"},
        )
        self.assertEqual(sw.status_code, 200, sw.text)
        self.assertEqual(sw.json()["result"]["profile"]["thinking_level"], "max")

        # Invalid thinking level rejected fail-closed
        bad = self.client.post(
            "/api/v1/model-profiles/claude-think/thinking",
            json={"payload": {"thinking_level": "turbo"}},
            headers={**self.h, "Idempotency-Key": "p-think-bad"},
        )
        self.assertEqual(bad.status_code, 422)

        # Invoke live model once consuming 600 tokens
        mock_complete.return_value = {
            "text": "ok", "profile_id": "claude-think", "usage_tokens": 600, "cost_cents": 3, "provider": "anthropic",
        }
        reg = {"profiles": {p["id"]: p["body"] for p in self.c.list_model_profiles()}}
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-ant-test"}, clear=False):
            self.c.invoke_model("claude-think", "first call", reg)

        # Verify GET /api/v1/model-usage reports exact persisted usage
        usage_res = self.client.get("/api/v1/model-usage", headers=self.h)
        self.assertEqual(usage_res.status_code, 200, usage_res.text)
        usage = usage_res.json()
        self.assertEqual(usage["total_tokens_used"], 600)
        self.assertEqual(usage["total_cost_cents"], 3)
        prof_u = next(u for u in usage["by_profile"] if u["profile_id"] == "claude-think")
        self.assertEqual(prof_u["tokens_used"], 600)
        self.assertEqual(prof_u["tokens_remaining"], 400)
        self.assertEqual(prof_u["utilization_pct"], 60.0)
        self.assertFalse(prof_u["budget_exhausted"])

        # Second call pushes usage to 1100 (>= 1000 profile budget), third call MUST fail closed
        mock_complete.return_value = {
            "text": "ok2", "profile_id": "claude-think", "usage_tokens": 500, "cost_cents": 2, "provider": "anthropic",
        }
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-ant-test"}, clear=False):
            self.c.invoke_model("claude-think", "second call", reg)
            with self.assertRaises(PermissionError) as ctx:
                self.c.invoke_model("claude-think", "third call blocked", reg)
        self.assertIn("token budget exhausted", str(ctx.exception))

        # Global token budget enforcement also fails closed across profiles
        self.c.patch_company_settings("human-ceo", {"FS_CORP_TOKEN_BUDGET": 1000})
        reg2 = {"profiles": {
            "other": {
                "provider": "openai", "model": "gpt-4o", "enabled": True,
                "capabilities": ["text"], "allowed_data": ["public"],
            }
        }}
        with patch.dict(os.environ, {"MODEL_PROVIDER_API_KEY": "test-oa"}, clear=False):
            with self.assertRaises(PermissionError) as gctx:
                self.c.invoke_model("other", "blocked by global", reg2)
        self.assertIn("Global token budget exhausted", str(gctx.exception))

    def test_api_manager_backend_direct_and_live_http_modes(self):
        with tempfile.TemporaryDirectory(prefix="fs-apiman-") as td:
            data_dir = Path(td) / "data"

            # 1. Direct SQLite DB mode (when service is stopped)
            direct = ApiManagerBackend(data_dir=data_dir)
            self.addCleanup(direct.close)
            self.assertEqual(direct.mode, "direct")
            snap = direct.snapshot()
            self.assertGreaterEqual(len(snap["profiles"]), 4)

            direct.save_profile({
                "id": "gemini-fast",
                "provider": "gemini",
                "model": "gemini-2.5-flash",
                "thinking_level": "low",
                "token_budget": 50000,
                "credential_ref": "GEMINI_API_KEY",
                "capabilities": ["text", "reasoning"],
                "allowed_data": ["public", "internal"],
                "enabled": True,
            })
            direct.switch_default_model("gemini-fast")
            direct.set_thinking_level("gemini-fast", "high")
            direct.set_global_token_budget(250000)

            snap2 = direct.snapshot()
            self.assertEqual(snap2["usage"]["active_default_profile_id"], "gemini-fast")
            self.assertEqual(snap2["usage"]["global_token_budget"], 250000)
            gf = next(p for p in snap2["profiles"] if p["id"] == "gemini-fast")
            self.assertEqual(gf["thinking_level"], "high")
            direct.close()

            # 2. Live HTTP loopback mode against ManagedServer sharing the same data_dir
            port, _ = select_port("127.0.0.1", 18821)
            srv = ManagedServer(host="127.0.0.1", port=port, data_dir=data_dir)
            srv.start(timeout=15.0)
            try:
                http_be = ApiManagerBackend(data_dir=data_dir, base_url=f"http://127.0.0.1:{port}")
                self.addCleanup(http_be.close)
                self.assertEqual(http_be.mode, "http")
                hsnap = http_be.snapshot()
                self.assertEqual(hsnap["usage"]["active_default_profile_id"], "gemini-fast")
                self.assertEqual(hsnap["usage"]["global_token_budget"], 250000)

                http_be.set_thinking_level("gemini-fast", "max")
                http_be.assign_role("department", "engineering", "gemini-fast")
                hsnap2 = http_be.snapshot()
                gf2 = next(p for p in hsnap2["profiles"] if p["id"] == "gemini-fast")
                self.assertEqual(gf2["thinking_level"], "max")

                # CLI --summary mode
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = api_manager_main(["--data-dir", str(data_dir), "--url", f"http://127.0.0.1:{port}", "--summary"])
                self.assertEqual(rc, 0)
                parsed = json.loads(buf.getvalue())
                self.assertEqual(parsed["active_default"], "gemini-fast")
                self.assertEqual(parsed["global_token_budget"], 250000)
            finally:
                srv.stop()

    def test_format_tokens_helper(self):
        self.assertEqual(format_tokens(None), "∞")
        self.assertEqual(format_tokens(450), "450")
        self.assertEqual(format_tokens(12500), "12.5k")
        self.assertEqual(format_tokens(2_500_000), "2.50M")

    @patch("company.model_provider.httpx.Client")
    def test_current_gemini_api_handling_and_model_discovery(self, client_cls):
        inst = client_cls.return_value.__enter__.return_value
        post = inst.post
        get = inst.get
        resp = post.return_value
        resp.status_code = 200
        resp.raise_for_status = lambda: None

        # 1. Gemini 3.1 Pro Preview uses thinkingLevel (never thinkingBudget), strips models/ prefix,
        #    filters thought:true parts, and records thoughtsTokenCount.
        resp.json.return_value = {
            "candidates": [{
                "content": {
                    "parts": [
                        {"text": "hidden chain of thought", "thought": True},
                        {"text": "Final verified answer."},
                    ]
                }
            }],
            "usageMetadata": {
                "promptTokenCount": 40,
                "candidatesTokenCount": 25,
                "thoughtsTokenCount": 110,
                "totalTokenCount": 175,
            },
        }
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "AIza-test-fallback"}, clear=False):
            os.environ.pop("GEMINI_API_KEY", None)
            out3 = complete(
                "g3",
                {"provider": "gemini", "model": "models/gemini-3.1-pro-preview", "thinking_level": "high"},
                "design",
            )
        self.assertEqual(out3["model"], "gemini-3.1-pro-preview")
        self.assertEqual(out3["text"], "Final verified answer.")
        self.assertEqual(out3["thoughts_tokens"], 110)
        self.assertEqual(out3["usage_tokens"], 175)
        self.assertTrue(post.call_args.args[0].endswith("/models/gemini-3.1-pro-preview:generateContent"))
        self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"], "AIza-test-fallback")
        body3 = post.call_args.kwargs["json"]
        self.assertEqual(body3["contents"][0]["role"], "user")
        self.assertEqual(body3["generationConfig"]["thinkingConfig"], {"thinkingLevel": "HIGH"})
        self.assertNotIn("thinkingBudget", body3["generationConfig"]["thinkingConfig"])

        # 2. Gemini 3 Pro with thinking_level=off maps to LOW (Pro rejects MINIMAL); Flash maps to MINIMAL
        with patch.dict(os.environ, {"GEMINI_API_KEY": "AIza-test"}, clear=False):
            complete("g3p", {"provider": "gemini", "model": "gemini-3.1-pro-preview", "thinking_level": "off"}, "hi")
            self.assertEqual(post.call_args.kwargs["json"]["generationConfig"]["thinkingConfig"], {"thinkingLevel": "LOW"})
            complete("g3f", {"provider": "gemini", "model": "gemini-3-flash-preview", "thinking_level": "off"}, "hi")
            self.assertEqual(post.call_args.kwargs["json"]["generationConfig"]["thinkingConfig"], {"thinkingLevel": "MINIMAL"})

            # 3. Gemini 2.5 Pro with off uses 128 (never 0 -> HTTP 400); auto-bumps maxOutputTokens above thinkingBudget
            complete("g25p", {"provider": "gemini", "model": "gemini-2.5-pro", "thinking_level": "off", "max_tokens": 512}, "hi")
            self.assertEqual(post.call_args.kwargs["json"]["generationConfig"]["thinkingConfig"], {"thinkingBudget": 128})
            complete("g25p-hi", {"provider": "gemini", "model": "gemini-2.5-pro", "thinking_level": "high", "max_tokens": 512}, "hi")
            cfg25 = post.call_args.kwargs["json"]["generationConfig"]
            self.assertEqual(cfg25["thinkingConfig"], {"thinkingBudget": 10240})
            self.assertGreater(cfg25["maxOutputTokens"], 10240)

            # 4. Gemini 2.5 Flash supports thinkingBudget=0 to disable thinking
            complete("g25f", {"provider": "gemini", "model": "gemini-2.5-flash", "thinking_level": "off"}, "hi")
            self.assertEqual(post.call_args.kwargs["json"]["generationConfig"]["thinkingConfig"], {"thinkingBudget": 0})

            # 5. Gemini 2.0 Flash omits thinkingConfig completely (avoids HTTP 400)
            complete("g20", {"provider": "gemini", "model": "gemini-2.0-flash", "thinking_level": "high"}, "hi")
            self.assertNotIn("thinkingConfig", post.call_args.kwargs["json"]["generationConfig"])

            # 6. Live Gemini model discovery filters generateContent, strips models/, sorts newest first
            get_resp = get.return_value
            get_resp.status_code = 200
            get_resp.raise_for_status = lambda: None
            get_resp.json.return_value = {
                "models": [
                    {"name": "models/embedding-001", "supportedGenerationMethods": ["embedContent"]},
                    {"name": "models/gemini-2.0-flash", "supportedGenerationMethods": ["generateContent"]},
                    {"name": "models/gemini-2.5-pro", "supportedGenerationMethods": ["generateContent"]},
                    {"name": "models/gemini-3.1-pro-preview", "supportedGenerationMethods": ["generateContent"]},
                ]
            }
            disc = list_provider_models("gemini", credential_ref="GEMINI_API_KEY")
            self.assertTrue(disc["ok"])
            self.assertEqual(
                disc["models"],
                ["gemini-3.1-pro-preview", "gemini-2.5-pro", "gemini-2.0-flash"],
            )

    def test_local_api_key_vault_permissions_masking_and_hot_reload(self):
        with tempfile.TemporaryDirectory(prefix="fs-vault-") as td:
            data_dir = Path(td) / "data"
            with patch.dict(os.environ, {"FS_CORP_DATA_DIR": str(data_dir)}, clear=False):
                os.environ.pop("GEMINI_API_KEY", None)
                self.assertFalse(credential_is_configured({"provider": "gemini", "credential_ref": "GEMINI_API_KEY"}))

                # Reject forbidden system env vars
                with self.assertRaises(ValueError):
                    set_local_secret(data_dir, "PATH", "/evil")
                with self.assertRaises(ValueError):
                    set_local_secret(data_dir, "FS_CORP_OWNER_TOKEN", "bad")

                # Save key to 0600 secrets.env -> immediately visible via hot-reload and masked in inventory
                saved = set_local_secret(data_dir, "GEMINI_API_KEY", "AIzaSyDemoSecretKey1234567890")
                self.assertEqual(saved["masked"], "AIza••••7890")
                sec_file = secrets_file_path(data_dir)
                self.assertTrue(sec_file.is_file())
                if os.name != "nt":
                    self.assertEqual(sec_file.stat().st_mode & 0o777, 0o600)

                self.assertTrue(credential_is_configured({"provider": "gemini", "credential_ref": "GEMINI_API_KEY"}))
                inv = list_api_key_inventory(data_dir)
                gem = next(k for k in inv if k["name"] == "GEMINI_API_KEY")
                self.assertTrue(gem["configured"])
                self.assertEqual(gem["source"], "vault")
                self.assertEqual(gem["masked"], "AIza••••7890")
                self.assertNotIn("DemoSecretKey", json.dumps(inv))

                # Confirm raw API key is NEVER written to SQLite when saving a profile via ApiManagerBackend
                be = ApiManagerBackend(data_dir=data_dir)
                self.addCleanup(be.close)
                be.save_profile({
                    "id": "gem3",
                    "provider": "gemini",
                    "model": "gemini-3.1-pro-preview",
                    "credential_ref": "GEMINI_API_KEY",
                    "thinking_level": "high",
                    "enabled": True,
                })
                raw_db = (data_dir / "company.db").read_bytes()
                self.assertNotIn(b"DemoSecretKey", raw_db)

                # Deleting key removes it immediately from vault and process env
                self.assertTrue(delete_local_secret(data_dir, "GEMINI_API_KEY"))
                self.assertFalse(credential_is_configured({"provider": "gemini", "credential_ref": "GEMINI_API_KEY"}))

    def test_macos_aqua_no_raw_tk_button_regression_guard(self):
        # macOS Aqua ignores bg= on tk.Button / tk.Checkbutton, producing white-on-white controls.
        # Both desktop Tk windows must use clam-styled ttk.Button / ttk.Checkbutton instead.
        import re

        pattern = re.compile(r"\btk\.(Button|Checkbutton)\(")
        for rel in ("company/api_manager_app.py", "company/desktop_launcher.py"):
            src = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIsNone(pattern.search(src), f"Raw tk.Button/Checkbutton found in {rel}")

    def test_fresh_managed_server_populates_floorplan_detects_vault_key_and_auto_assigns(self):
        import urllib.request

        with tempfile.TemporaryDirectory(prefix="fs-zero-type-") as td:
            data_dir = Path(td) / "data"
            port, _ = select_port("127.0.0.1", 18845)
            srv = ManagedServer(host="127.0.0.1", port=port, data_dir=data_dir)
            srv.start(timeout=15.0)
            try:
                token = (data_dir / "owner.token").read_text(encoding="utf-8").strip()
                hdrs = {"Authorization": f"Bearer {token}"}

                def get_json(path):
                    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", headers=hdrs)
                    with urllib.request.urlopen(req, timeout=5) as r:
                        return json.loads(r.read().decode("utf-8"))

                # 1. Floorplan & departments are immediately populated on first boot (zero typing/clicking)
                hq = get_json("/api/v1/headquarters")
                self.assertEqual(len(hq["floorplans"]), 1)
                self.assertGreaterEqual(len(hq["rooms"]), 14)
                self.assertGreaterEqual(len(hq["departments"]), 14)

                # 2. Before saving any key, auto-assign honestly reports no active keys
                be = ApiManagerBackend(data_dir=data_dir, base_url=f"http://127.0.0.1:{port}")
                self.addCleanup(be.close)
                empty_auto = be.auto_assign_roles(overwrite_existing=False)
                self.assertFalse(empty_auto["ok"])

                # 3. Save GEMINI_API_KEY via API Manager -> ALREADY-RUNNING server detects it live!
                be.save_api_key("GEMINI_API_KEY", "AIzaSyLiveHotSyncKey7788")
                mp = get_json("/api/v1/model-profiles")
                active_names = {k["name"]: k for k in mp["active_keys"]}
                self.assertIn("GEMINI_API_KEY", active_names)
                self.assertEqual(active_names["GEMINI_API_KEY"]["source"], "vault")
                self.assertEqual(active_names["GEMINI_API_KEY"]["masked"], "AIza••••7788")
                self.assertNotIn("LiveHotSyncKey", json.dumps(mp))

                sec = get_json("/api/v1/settings/secrets-status")
                gem_sec = next(s for s in sec["secrets"] if s["name"] == "GEMINI_API_KEY")
                self.assertTrue(gem_sec["configured"])

                # 4. One-click auto-assign provisions Gemini models & assigns company + departments + consultant
                auto = be.auto_assign_roles(overwrite_existing=False)
                self.assertTrue(auto["ok"], auto)
                self.assertIn("google-gemini", auto["created_profiles"])
                self.assertIn("google-gemini-flash", auto["created_profiles"])
                self.assertEqual(auto["primary_profile_id"], "google-gemini")
                self.assertEqual(auto["fast_profile_id"], "google-gemini-flash")
                self.assertGreaterEqual(len(auto["assigned"]), 15)

                ma = get_json("/api/v1/model-assignments")
                by_scope = {(r["scope_kind"], r["scope_id"]): r for r in ma["roles"]}
                self.assertEqual(by_scope[("company", "default")]["effective_profile_id"], "google-gemini")
                self.assertEqual(by_scope[("department", "engineering")]["effective_profile_id"], "google-gemini")
                self.assertEqual(by_scope[("department", "marketing")]["effective_profile_id"], "google-gemini-flash")
                self.assertEqual(by_scope[("position", "master-consultant")]["effective_profile_id"], "google-gemini")
                self.assertTrue(by_scope[("department", "engineering")]["effective_profile"]["credential_configured"])

                # 5. Manual pin is preserved when overwrite_existing=False, replaced when overwrite_existing=True
                be.assign_role("department", "engineering", "google-gemini-3-pro")
                auto2 = be.auto_assign_roles(overwrite_existing=False)
                self.assertTrue(auto2["ok"])
                ma2 = get_json("/api/v1/model-assignments")
                by_scope2 = {(r["scope_kind"], r["scope_id"]): r for r in ma2["roles"]}
                self.assertEqual(by_scope2[("department", "engineering")]["effective_profile_id"], "google-gemini-3-pro")

                auto3 = be.auto_assign_roles(overwrite_existing=True)
                self.assertTrue(auto3["ok"])
                ma3 = get_json("/api/v1/model-assignments")
                by_scope3 = {(r["scope_kind"], r["scope_id"]): r for r in ma3["roles"]}
                self.assertEqual(by_scope3[("department", "engineering")]["effective_profile_id"], "google-gemini")
            finally:
                srv.stop()


if __name__ == "__main__":
    unittest.main()
