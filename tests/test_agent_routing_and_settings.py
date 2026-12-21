"""Tests for universal Agent API registry, per-role routing, and Desk/Companion Settings pages."""
from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from company.model_provider import complete
from company.service import DESK_HTML
from tests.env_guard import AmbientEnvIsolatedTestCase
from tests.test_api import owner_client

ROOT = Path(__file__).resolve().parents[1]


class AgentRoutingAndSettingsTests(AmbientEnvIsolatedTestCase):
    def setUp(self):
        super().setUp()
        self.c, self.client = owner_client()
        self.addCleanup(self.c.close)
        self.c.seed_catalog(ROOT / "config" / "departments.json")
        self.h = {"Authorization": "Bearer owner-token"}

    def _pair(self, level: str) -> dict:
        issued = self.c.create_pairing_ticket("human-ceo", "https://192.168.4.100", access_level=level)
        redeemed = self.c.redeem_pairing_ticket(issued["ticket"])
        return {"Authorization": f"Bearer {redeemed['token']}"}

    def test_upsert_probe_toggle_delete_agent_api_profiles_and_security_guards(self):
        # 1. Seed starter profiles
        seeded = self.client.post(
            "/api/v1/model-profiles/seed-defaults",
            json={"payload": {}},
            headers={**self.h, "Idempotency-Key": "seed-models-1"},
        )
        self.assertEqual(seeded.status_code, 200, seeded.text)
        self.assertGreaterEqual(seeded.json()["result"]["created"], 4)

        # 2. Reject raw API key pasted into credential_ref
        bad_cred = self.client.post(
            "/api/v1/model-profiles",
            json={"payload": {
                "id": "bad-key",
                "provider": "openai",
                "model": "gpt-4o",
                "credential_ref": "sk-proj-secret12345",
            }},
            headers={**self.h, "Idempotency-Key": "bad-cred-1"},
        )
        self.assertEqual(bad_cred.status_code, 422)
        self.assertIn("environment variable name", bad_cred.text)

        # 3. Reject secret Authorization header in stored profile
        bad_hdr = self.client.post(
            "/api/v1/model-profiles",
            json={"payload": {
                "id": "bad-hdr",
                "provider": "openai",
                "model": "gpt-4o",
                "headers": {"Authorization": "Bearer leaked"},
            }},
            headers={**self.h, "Idempotency-Key": "bad-hdr-1"},
        )
        self.assertEqual(bad_hdr.status_code, 422)

        # 4. Reject non-loopback plain http:// base_url
        bad_url = self.client.post(
            "/api/v1/model-profiles",
            json={"payload": {
                "id": "bad-http",
                "provider": "openai-compatible",
                "model": "custom",
                "base_url": "http://api.example.com/v1",
            }},
            headers={**self.h, "Idempotency-Key": "bad-url-1"},
        )
        self.assertEqual(bad_url.status_code, 422)

        # 5. Create custom Gemini + keyless local Ollama + custom HTTP agent profiles
        gemini = self.client.post(
            "/api/v1/model-profiles",
            json={"payload": {
                "id": "gemini-architect",
                "label": "Gemini 2.5 Pro Architect",
                "provider": "gemini",
                "model": "gemini-2.5-pro",
                "credential_ref": "MY_CUSTOM_GEMINI_KEY",
                "capabilities": ["text", "code_review", "reasoning"],
                "allowed_data": ["public", "internal"],
                "cents_per_1k_tokens": 5,
                "max_tokens": 4096,
                "enabled": True,
            }},
            headers={**self.h, "Idempotency-Key": "save-gem-1"},
        )
        self.assertEqual(gemini.status_code, 200, gemini.text)
        prof = gemini.json()["result"]["profile"]
        self.assertEqual(prof["id"], "gemini-architect")
        self.assertEqual(prof["credential_ref"], "MY_CUSTOM_GEMINI_KEY")
        self.assertFalse(prof["credential_configured"])

        ollama = self.client.post(
            "/api/v1/model-profiles",
            json={"payload": {
                "id": "ollama-local-coder",
                "provider": "ollama",
                "model": "qwen2.5-coder:32b",
                "base_url": "http://127.0.0.1:11434/v1",
                "credential_ref": None,
                "capabilities": ["text", "code_review", "code_generation"],
                "allowed_data": ["public", "internal", "restricted"],
                "enabled": True,
            }},
            headers={**self.h, "Idempotency-Key": "save-ollama-1"},
        )
        self.assertEqual(ollama.status_code, 200, ollama.text)
        self.assertTrue(ollama.json()["result"]["profile"]["credential_configured"])

        # 6. Custom credential_ref appears in secrets-status without ever exposing secret value
        with patch.dict(os.environ, {"MY_CUSTOM_GEMINI_KEY": "super-secret-value"}, clear=False):
            sec = self.client.get("/api/v1/settings/secrets-status", headers=self.h)
            self.assertEqual(sec.status_code, 200)
            self.assertNotIn("super-secret-value", sec.text)
            rows = {r["name"]: r["configured"] for r in sec.json()["secrets"]}
            self.assertTrue(rows.get("MY_CUSTOM_GEMINI_KEY"))

        # 7. Probe readiness (non-live check)
        probe = self.client.post(
            "/api/v1/model-profiles/gemini-architect/probe",
            json={"payload": {"live": False}},
            headers=self.h,
        )
        self.assertEqual(probe.status_code, 200)
        self.assertFalse(probe.json()["ready"])
        self.assertIn("MY_CUSTOM_GEMINI_KEY", probe.json()["detail"])

        # 8. Toggle & delete unused profile
        toggled = self.client.post(
            "/api/v1/model-profiles/gemini-architect/toggle",
            json={"payload": {"enabled": False}},
            headers={**self.h, "Idempotency-Key": "toggle-gem-1"},
        )
        self.assertEqual(toggled.status_code, 200)
        self.assertFalse(toggled.json()["result"]["profile"]["enabled"])

        deleted = self.client.delete(
            "/api/v1/model-profiles/gemini-architect",
            headers={**self.h, "Idempotency-Key": "del-gem-1"},
        )
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(deleted.json()["result"]["deleted"], "gemini-architect")

    def test_assign_any_agent_api_to_any_role_inheritance_and_resolution(self):
        # Create two distinct profiles
        for pid, body in (
            ("mock-default", {
                "id": "mock-default", "provider": "mock", "model": "fixture-a",
                "capabilities": ["text", "code_review"], "allowed_data": ["public", "internal"], "enabled": True,
            }),
            ("ollama-restricted", {
                "id": "ollama-restricted", "provider": "ollama", "model": "qwen2.5-coder:32b",
                "base_url": "http://127.0.0.1:11434/v1", "credential_ref": None,
                "capabilities": ["text", "code_review", "code_generation"],
                "allowed_data": ["public", "internal", "restricted"], "enabled": True,
            }),
            ("claude-consultant", {
                "id": "claude-consultant", "provider": "anthropic", "model": "claude-sonnet-4-20250514",
                "credential_ref": "ANTHROPIC_API_KEY",
                "capabilities": ["text", "reasoning", "code_review"],
                "allowed_data": ["public", "internal"], "enabled": True,
            }),
        ):
            r = self.client.post(
                "/api/v1/model-profiles",
                json={"payload": body},
                headers={**self.h, "Idempotency-Key": f"prof-{pid}"},
            )
            self.assertEqual(r.status_code, 200, r.text)

        # Hire an employee to test employee-level override too
        self.c.hire_employee(
            "human-ceo",
            "emp-ada",
            "engineering:Principal Architect",
            "Ada Lovelace",
            {"focus": "systems"},
            "Systems architect",
        )
        emp_id = "emp-ada"

        # 1. Assign Company Default -> mock-default
        r1 = self.client.post(
            "/api/v1/model-assignments",
            json={"payload": {"scope_kind": "company", "scope_id": "default", "profile_id": "mock-default"}},
            headers={**self.h, "Idempotency-Key": "assign-co-1"},
        )
        self.assertEqual(r1.status_code, 200, r1.text)

        # 2. Assign Engineering Department -> ollama-restricted
        r2 = self.client.post(
            "/api/v1/model-assignments",
            json={"payload": {"scope_kind": "department", "scope_id": "engineering", "profile_id": "ollama-restricted"}},
            headers={**self.h, "Idempotency-Key": "assign-dept-1"},
        )
        self.assertEqual(r2.status_code, 200, r2.text)

        # 3. Assign Master Consultant role -> claude-consultant
        r3 = self.client.post(
            "/api/v1/model-assignments",
            json={"payload": {"scope_kind": "position", "scope_id": "master-consultant", "profile_id": "claude-consultant"}},
            headers={**self.h, "Idempotency-Key": "assign-pos-1"},
        )
        self.assertEqual(r3.status_code, 200, r3.text)

        # 4. Assign specific hired employee -> claude-consultant
        r4 = self.client.post(
            "/api/v1/model-assignments",
            json={"payload": {"scope_kind": "employee", "scope_id": emp_id, "profile_id": "claude-consultant"}},
            headers={**self.h, "Idempotency-Key": "assign-emp-1"},
        )
        self.assertEqual(r4.status_code, 200, r4.text)

        # 5. Deleting an actively assigned profile MUST fail closed (422)
        del_busy = self.client.delete(
            "/api/v1/model-profiles/ollama-restricted",
            headers={**self.h, "Idempotency-Key": "del-busy-1"},
        )
        self.assertEqual(del_busy.status_code, 422)

        # 6. Inspect Role Matrix
        ma = self.client.get("/api/v1/model-assignments", headers=self.h)
        self.assertEqual(ma.status_code, 200, ma.text)
        roles = {(r["scope_kind"], r["scope_id"]): r for r in ma.json()["roles"]}
        self.assertEqual(roles[("company", "default")]["effective_profile_id"], "mock-default")
        self.assertEqual(roles[("department", "finance")]["effective_profile_id"], "mock-default")
        self.assertEqual(roles[("department", "finance")]["inherited_from"], "company")
        self.assertEqual(roles[("department", "engineering")]["effective_profile_id"], "ollama-restricted")
        self.assertEqual(roles[("position", "master-consultant")]["effective_profile_id"], "claude-consultant")
        self.assertEqual(roles[("employee", emp_id)]["effective_profile_id"], "claude-consultant")

        # 7. Resolve live routing for roles + data classification enforcement
        res_eng = self.client.get(
            "/api/v1/model-routing/resolve?department_id=engineering&capability=code_generation&classification=restricted",
            headers=self.h,
        )
        self.assertEqual(res_eng.status_code, 200, res_eng.text)
        self.assertEqual(res_eng.json()["profile_id"], "ollama-restricted")

        res_fin_restricted = self.client.get(
            "/api/v1/model-routing/resolve?department_id=finance&capability=text&classification=restricted",
            headers=self.h,
        )
        self.assertEqual(res_fin_restricted.status_code, 404)

        res_mc = self.client.get(
            "/api/v1/model-routing/resolve?position_id=master-consultant&capability=reasoning&classification=internal",
            headers=self.h,
        )
        self.assertEqual(res_mc.status_code, 200, res_mc.text)
        self.assertEqual(res_mc.json()["profile_id"], "claude-consultant")

        # 8. Clear employee pin -> reverts to inheriting engineering department
        cleared = self.client.delete(
            f"/api/v1/model-assignments/employee/{emp_id}",
            headers={**self.h, "Idempotency-Key": "clear-emp-1"},
        )
        self.assertEqual(cleared.status_code, 200, cleared.text)
        ma2 = self.client.get("/api/v1/model-assignments", headers=self.h).json()
        roles2 = {(r["scope_kind"], r["scope_id"]): r for r in ma2["roles"]}
        self.assertIsNone(roles2[("employee", emp_id)]["direct_profile_id"])
        self.assertEqual(roles2[("employee", emp_id)]["effective_profile_id"], "ollama-restricted")
        self.assertEqual(roles2[("employee", emp_id)]["inherited_from"], "department")

    def test_scope_enforcement_admin_allowed_readonly_denied(self):
        ro_h = self._pair("read_only")
        admin_h = self._pair("admin")

        denied = self.client.post(
            "/api/v1/model-profiles",
            json={"payload": {"id": "ro-nope", "provider": "mock", "model": "x"}},
            headers={**ro_h, "Idempotency-Key": "ro-prof-1"},
        )
        self.assertEqual(denied.status_code, 403)

        allowed = self.client.post(
            "/api/v1/model-profiles",
            json={"payload": {"id": "admin-ok", "provider": "mock", "model": "fixture"}},
            headers={**admin_h, "Idempotency-Key": "adm-prof-1"},
        )
        self.assertEqual(allowed.status_code, 200, allowed.text)

        assign_ok = self.client.post(
            "/api/v1/model-assignments",
            json={"payload": {"scope_kind": "department", "scope_id": "product", "profile_id": "admin-ok"}},
            headers={**admin_h, "Idempotency-Key": "adm-assign-1"},
        )
        self.assertEqual(assign_ok.status_code, 200, assign_ok.text)

    @patch("company.model_provider.httpx.Client")
    def test_gemini_and_custom_agent_and_keyless_ollama_protocols(self, client_cls):
        resp = client_cls.return_value.__enter__.return_value.post.return_value
        resp.status_code = 200
        resp.raise_for_status = lambda: None

        # Gemini
        resp.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "gemini ok"}]}}],
            "usageMetadata": {"totalTokenCount": 42},
        }
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-gem"}, clear=False):
            g_out = complete("gem", {"provider": "gemini", "model": "gemini-2.5-pro"}, "hello")
        self.assertEqual(g_out["text"], "gemini ok")
        self.assertEqual(g_out["usage_tokens"], 42)

        # Custom HTTP Agent
        resp.json.return_value = {"output": "custom agent ok", "usage_tokens": 17}
        with patch.dict(os.environ, {"CUSTOM_AGENT_KEY": "test-custom"}, clear=False):
            c_out = complete(
                "custom",
                {
                    "provider": "custom-agent",
                    "model": "agent-v1",
                    "base_url": "https://agent.example.com/run",
                    "credential_ref": "CUSTOM_AGENT_KEY",
                },
                "hello",
            )
        self.assertEqual(c_out["text"], "custom agent ok")
        self.assertEqual(c_out["usage_tokens"], 17)

        # Keyless local Ollama via Company.invoke_model
        resp.json.return_value = {
            "choices": [{"message": {"content": "ollama local ok"}}],
            "usage": {"total_tokens": 25},
        }
        reg = {"profiles": {
            "ollama": {
                "provider": "ollama",
                "model": "qwen2.5-coder:32b",
                "base_url": "http://127.0.0.1:11434/v1",
                "credential_ref": None,
                "enabled": True,
                "capabilities": ["text"],
                "allowed_data": ["restricted"],
            }
        }}
        with patch.dict(os.environ, {}, clear=True):
            o_out = self.c.invoke_model("ollama", "hello", reg)
        self.assertEqual(o_out["text"], "ollama local ok")

    def test_desk_and_companion_settings_and_routing_contracts(self):
        self.assertIn('id="agent-routing"', DESK_HTML)
        self.assertIn('id="settings"', DESK_HTML)
        self.assertIn('href="#agent-routing"', DESK_HTML)
        self.assertIn('href="#settings"', DESK_HTML)
        self.assertIn('/static/hq/settings-ui.js', DESK_HTML)
        self.assertIn('id="agent-profile-save-btn" data-model-assign="1" disabled', DESK_HTML)
        self.assertIn('id="settings-runtime-save-btn" data-settings-pause="1" disabled', DESK_HTML)
        self.assertTrue((ROOT / "assets" / "hq" / "settings-ui.js").is_file())
        self.assertTrue((ROOT / "companion" / "src" / "AgentRoutingPanel.tsx").is_file())


if __name__ == "__main__":
    unittest.main()
