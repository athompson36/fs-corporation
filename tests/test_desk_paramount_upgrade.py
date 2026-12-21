"""Tests for ADR-079: Paramount CEO Dashboard UI, Interactive 3D Campus, and Full Feature Coverage."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from company.core import Company, now
from company.service import DESK_HTML, create_app
from tests.test_core import install, policy

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config" / "departments.json"


class DeskParamountUpgradeTests(unittest.TestCase):
    def setUp(self):
        self.c = Company()
        install(self.c, policy(self.c))
        self.c.seed_catalog(CATALOG)
        self.c.register_identity("human-ceo", "owner", "owner-token")
        self.c.register_identity("reader", "service", "reader-token", ["company.read", "organization.read"])
        self.client = TestClient(create_app(self.c))
        self.owner_headers = {"Authorization": "Bearer owner-token"}
        self.reader_headers = {"Authorization": "Bearer reader-token"}
        self.addCleanup(self.c.close)

    def test_governance_endpoint_auth_and_summary(self):
        self.assertEqual(self.client.get("/api/v1/governance").status_code, 401)
        res = self.client.get("/api/v1/governance", headers=self.reader_headers)
        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertFalse(body["paused"])
        self.assertGreaterEqual(body["policy"]["version"], 1)
        self.assertIsInstance(body["versions"], list)
        self.assertIsInstance(body["proposals"], list)
        self.assertIsInstance(body["delegations"], list)

        # Pause & create delegation and verify governance reflects confirmed persisted state
        self.c.pause("human-ceo", True)
        self.c.create_delegation(
            "human-ceo",
            grantee="engineering:VP Engineering",
            actions=["draft"],
            projects=["alpha"],
            budget_cents=5000,
            per_action_cents=1000,
            expires_at="2028-01-01T00:00:00+00:00",
        )
        res2 = self.client.get("/api/v1/governance", headers=self.owner_headers)
        self.assertEqual(res2.status_code, 200)
        b2 = res2.json()
        self.assertTrue(b2["paused"])
        self.assertEqual(len(b2["delegations"]), 1)
        self.assertEqual(b2["delegations"][0]["grantee"], "engineering:VP Engineering")
        self.assertEqual(b2["delegations"][0]["actions"], ["draft"])

    def test_signals_list_endpoint_auth_and_records(self):
        self.assertEqual(self.client.get("/api/v1/signals").status_code, 401)
        ts = now().isoformat()
        sid = self.c.ingest_signal(
            source="https://example.org/sdk-notes",
            title="SDK 4.2 Released",
            published_at=ts,
            observed_at=ts,
            summary="Adds streaming tool calls",
        )
        res = self.client.get("/api/v1/signals", headers=self.reader_headers)
        self.assertEqual(res.status_code, 200, res.text)
        signals = res.json()["signals"]
        self.assertEqual(len(signals), 1)
        self.assertEqual(signals[0]["id"], sid)
        self.assertEqual(signals[0]["body"]["title"], "SDK 4.2 Released")

    def test_static_3d_and_executive_assets_served(self):
        for path, marker in [
            ("/static/hq/world-3d.js", "FSWorld3D"),
            ("/static/hq/desk-ui.css", ".ceo-command-bar"),
            ("/static/hq/desk-features.js", "FSDeskFeatures"),
            ("/static/hq/world-engine.js", "sync3DState"),
        ]:
            res = self.client.get(path)
            self.assertEqual(res.status_code, 200, f"{path} failed")
            self.assertIn(marker, res.text)

    def test_desk_html_has_zero_overlap_css_fixes_and_3d_campus(self):
        # Legacy checkbox & crushed-HQ CSS bugs must not regress
        self.assertNotIn("max-height: 16rem", DESK_HTML)
        self.assertNotRegex(DESK_HTML, r"\ninput,\s*textarea\s*\{")
        self.assertIn('/static/hq/desk-ui.css', DESK_HTML)
        self.assertIn('/static/hq/world-3d.js', DESK_HTML)
        self.assertIn('/static/hq/desk-features.js', DESK_HTML)

        # 3D Campus stage & controls
        for marker in [
            'id="hq-3d-canvas"',
            'data-hq-view="3d"',
            'data-hq-3d-preset="orbit"',
            'data-hq-3d-preset="low"',
            'data-hq-3d-preset="aerial"',
            'data-hq-3d-theme="cosmic"',
            'data-hq-3d-theme="dusk"',
            'data-hq-3d-theme="blueprint"',
            'id="hq-3d-autorotate"',
        ]:
            self.assertIn(marker, DESK_HTML)

    def test_desk_html_exposes_all_documented_features_fail_closed(self):
        # Command bar, Governance, Escalations, Projects/Hardware, People/Dev, Facilities, Intelligence, Usage, Worker Hosts
        for marker in [
            'id="ceo-command-bar"',
            'id="ceo-pause-toggle-btn"',
            'data-domain-tab="all"',
            'id="owner-inbox-list"',
            'id="governance"',
            'id="gov-policy-form"',
            'id="gov-delegation-form"',
            'id="gov-diff-drawer"',
            'id="project-enroll-form"',
            'id="enroll-project-platform"',
            'id="project-detail-drawer"',
            'id="people-dev-drawer"',
            'id="hire-employee-form"',
            'id="schedule-training-btn"',
            'id="facilities-expansions-list"',
            'id="intelligence-signals-list"',
            'id="intelligence-signal-form"',
            'id="intelligence-brief-form"',
            'id="agent-usage-benchmarks"',
            'id="worker-hosts-list"',
            'id="worker-host-form"',
            'id="ops-prune-idempotency-btn"',
        ]:
            self.assertIn(marker, DESK_HTML)

        # Every new mutating submit/action button with data-req-scope or ceo-pause-toggle-btn starts disabled in markup
        self.assertRegex(
            DESK_HTML,
            r'<button[^>]*id="ceo-pause-toggle-btn"[^>]*\bdisabled\b',
        )
        for m in re.finditer(r'<button[^>]*data-req-scope="[^"]+"[^>]*>', DESK_HTML):
            self.assertIn("disabled", m.group(0), f"Mutating button must default disabled: {m.group(0)}")


if __name__ == "__main__":
    unittest.main()
