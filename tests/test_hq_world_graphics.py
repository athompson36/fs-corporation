"""Interactive HQ world graphics, layered sprites, room detail & scope gates (v0.3.92)."""
from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from company import __version__
from company.core import Company
from company.service import DESK_HTML, create_app
from tests.test_core import install, policy, qc_pass

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config" / "departments.json"
SPRITES = ROOT / "config" / "sprite-sets.json"


class HqWorldGraphicsTests(unittest.TestCase):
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

    def test_version_lockstep_includes_pyproject(self):
        pyproject = (ROOT / "pyproject.toml").read_text()
        companion_pkg = json.loads((ROOT / "companion" / "package.json").read_text())
        self.assertIn(f'version = "{__version__}"', pyproject)
        self.assertEqual(companion_pkg["version"], __version__)
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")

    def test_sprite_sets_catalog_api_and_validation(self):
        self.assertEqual(self.client.get("/api/v1/sprite-sets").status_code, 401)
        res = self.client.get("/api/v1/sprite-sets", headers=self.reader_headers)
        self.assertEqual(res.status_code, 200, res.text)
        sets = {item["id"]: item for item in res.json()["sprite_sets"]}
        for expected in ("default", "executive", "engineering", "creative", "quality", "operations"):
            self.assertIn(expected, sets)
            self.assertTrue(sets[expected]["body"])
            self.assertTrue(sets[expected]["allowed_palettes"])

        self.c.hire_employee(
            "human-ceo", "maya", "art:UI Designer", "Maya", {"craft": 9}, "Visual systems designer."
        )
        sprite = self.c.set_worker_sprite(
            "human-ceo", "maya", "creative", body="smock", palette="ultraviolet",
            accessories={"eyewear": "visor", "headwear": "beret", "badge": "spark"},
        )
        self.assertEqual(sprite["sprite_set"], "creative")
        self.assertEqual(sprite["body"], "smock")
        self.assertEqual(sprite["accessories"]["headwear"], "beret")
        # Fail closed on body/accessory from another sprite set
        with self.assertRaises(ValueError):
            self.c.set_worker_sprite("human-ceo", "maya", "creative", body="labcoat")
        with self.assertRaises(ValueError):
            self.c.set_worker_sprite("human-ceo", "maya", "creative", accessories={"headwear": "hardhat"})

    def test_floorplan_room_detail_queries_persisted_department_work(self):
        plan = self.c.default_floorplan_for("human-ceo")
        eng_room = next(r for r in plan["rooms"] if r["department_id"] == "engineering")
        empty = self.c.room_detail(eng_room["id"])
        self.assertEqual(empty["source"], "persisted_events")
        self.assertEqual(empty["tasks"], [])
        self.assertEqual(empty["deliverables"], [])
        self.assertEqual(empty["costs"], {"simulated_spend_cents": 0, "reserved_cents": 0})
        self.assertEqual(empty["activity"], [])

        # Add real persisted staff, task, artifact, model assignment, and activity session
        self.c.hire_employee("human-ceo", "ada", "engineering:Developer", "Ada", {}, "Systems eng.")
        self.c.set_worker_sprite("human-ceo", "ada", "engineering", body="hoodie", palette="cosmic")
        self.c.enroll_project("human-ceo", "app", "Persisted floorplan work")
        self.c.appoint_head("human-ceo", "engineering", "head")
        self.c.dispatch_project_brief("human-ceo", "app", "Ship API", {"engineering": 100}, "All tests green")
        with tempfile.TemporaryDirectory() as td:
            art_hash = self.c.store_artifact("head", "eng-t1", "app", b"hello world", td)
        t = self.c.execute_mock(actor="head", project="app", action="draft", cost=42, task_id="eng-t1")
        qc_pass(self.c, t)
        self.c.create_owner_request(
            "human-ceo", "engineering", "feedback", "Confirm architecture", "Need sign-off", project_id="app"
        )

        detail = self.c.room_detail(eng_room["id"])
        self.assertEqual(detail["source"], "persisted_events")
        self.assertEqual([s["id"] for s in detail["staff"]], ["ada"])
        self.assertEqual(detail["staff"][0]["sprite"]["sprite_set"], "engineering")
        self.assertEqual([task["id"] for task in detail["tasks"]], ["eng-t1"])
        self.assertEqual([d["hash"] for d in detail["deliverables"]], [art_hash])
        self.assertEqual(detail["costs"]["simulated_spend_cents"], 42)
        self.assertEqual(len(detail["activity"]), 1)
        self.assertEqual(detail["activity"][0]["kind"], "context_request")

        hq = self.c.headquarters()
        self.assertEqual(hq["active_floorplan_id"], plan["id"])
        # 1 QC review session (from qc_pass) + 1 context_request session (in engineering)
        self.assertEqual(hq["open_activity_count"], 2)
        hq_eng = next(r for r in hq["rooms"] if r["id"] == eng_room["id"])
        self.assertEqual(hq_eng["open_activity_count"], 1)
        self.assertEqual(hq_eng["activity_kinds"], ["context_request"])
        hq_qc = next(r for r in hq["rooms"] if r["department_id"] == "quality")
        self.assertEqual(hq_qc["activity_kinds"], ["review"])

    def test_static_hq_world_assets_served(self):
        for rel, marker in (
            ("/static/hq/sprites.js", "FSWorldSprites"),
            ("/static/hq/furniture.js", "FSWorldFurniture"),
            ("/static/hq/world-engine.js", "FSWorldEngine"),
            ("/static/hq/world.css", ".hq-stage"),
        ):
            r = self.client.get(rel)
            self.assertEqual(r.status_code, 200, rel)
            self.assertIn(marker, r.text, rel)

    def test_desk_closes_floorplan_and_local_enroll_scope_gates(self):
        self.assertRegex(
            DESK_HTML,
            r'id="default-floorplan-btn"[^>]*\bdisabled\b|\bdisabled\b[^>]*id="default-floorplan-btn"',
        )
        self.assertRegex(
            DESK_HTML,
            r'id="hq-architect-toggle"[^>]*\bdisabled\b|\bdisabled\b[^>]*id="hq-architect-toggle"',
        )
        idx = DESK_HTML.find("function setOrgMutateEnabled")
        self.assertIn("default-floorplan-btn", DESK_HTML[idx : idx + 1500])
        fp_idx = DESK_HTML.find("default-floorplan-btn').addEventListener")
        self.assertIn("orgWriteEnabled", DESK_HTML[fp_idx : fp_idx + 800])
        self.assertIn("403", DESK_HTML[fp_idx : fp_idx + 800])
        self.assertIn("data-local-enroll", DESK_HTML)
        en_idx = DESK_HTML.find("function setDispatchEnrollEnabled")
        self.assertIn("data-local-enroll", DESK_HTML[en_idx : en_idx + 600])
        # Root owner wildcard scope '*' must unlock desk mutation gates
        sess_idx = DESK_HTML.find("async function applyFinancePauseFromSession")
        sess_chunk = DESK_HTML[sess_idx : sess_idx + 900]
        self.assertIn("scopes.indexOf('*')", sess_chunk)
        self.assertIn("hasWildcard", sess_chunk)

    def test_desk_and_companion_wire_interactive_world(self):
        self.assertIn("/static/hq/world.css", DESK_HTML)
        self.assertIn("/static/hq/sprites.js", DESK_HTML)
        self.assertIn("/static/hq/furniture.js", DESK_HTML)
        self.assertIn("/static/hq/world-engine.js", DESK_HTML)
        self.assertIn("hq-architect-panel", DESK_HTML)
        self.assertIn("worker-studio-host", DESK_HTML)
        self.assertIn("hq-minimap-svg", DESK_HTML)

        world_view = (ROOT / "companion" / "src" / "world" / "HqWorldView.tsx").read_text()
        sprite_avatar = (ROOT / "companion" / "src" / "world" / "SpriteAvatar.tsx").read_text()
        self.assertIn("Interactive HQ world", world_view)
        self.assertIn("SpriteCustomizer", sprite_avatar)
        self.assertIn("neutral placeholder", sprite_avatar)

    def test_boardroom_live_meeting_chat_extends_to_panel_bottom(self):
        css = self.client.get("/static/hq/world.css")
        self.assertEqual(css.status_code, 200)
        split_at = css.text.index("@media (max-width: 920px)")
        desktop_css = css.text[:split_at]
        mobile_block = css.text[split_at:]

        # Desktop 2-column Boardroom grid must stretch full height and let chat fill down to bottom controls
        two_col = re.search(r"\.meet-two-col\s*\{([^}]+)\}", desktop_css)
        self.assertIsNotNone(two_col, "missing .meet-two-col rule")
        self.assertIn("grid-template-rows: minmax(0, 1fr);", two_col.group(1))

        turns_rule = re.search(r"\.meet-turns-scroll\s*\{([^}]+)\}", desktop_css)
        self.assertIsNotNone(turns_rule, "missing .meet-turns-scroll rule")
        self.assertIn("flex: 1 1 0%;", turns_rule.group(1))
        self.assertIn("max-height: none;", turns_rule.group(1))
        self.assertNotIn("max-height: 14rem", turns_rule.group(1))

        # Stacked narrow-screen fallback must switch to flex column so sidebar never overlaps chat controls
        self.assertIn("flex-direction: column;", mobile_block)

        # Boardroom controller must hide empty log when creating a meeting and scroll #meeting-turns directly
        js = self.client.get("/static/hq/boardroom.js")
        self.assertEqual(js.status_code, 200)
        self.assertIn("turnsEl.hidden = !m;", js.text)
        self.assertIn("log.scrollTop = log.scrollHeight;", js.text)


if __name__ == "__main__":
    unittest.main()
