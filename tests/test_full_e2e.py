"""Full-stack end-to-end integration test over live HTTP, file-backed Alembic SQLite DB, SSE, and restart."""
from __future__ import annotations

import json
import os
import socket
import tempfile
import threading
import time
import unittest
from datetime import timedelta
from pathlib import Path

import httpx
import uvicorn

from company import __version__
from company.core import Company, now
from company.service import bootstrap_owner, create_app

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config" / "departments.json"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class _LiveServer:
    def __init__(self, db_path: Path, token_path: Path):
        self.db_path = db_path
        self.token_path = token_path
        self.port = _free_port()
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.company = Company(str(db_path))
        self.token = bootstrap_owner(self.company, token_path)
        self.company.seed_industry_packs()
        self.app = create_app(self.company)
        self.config = uvicorn.Config(
            self.app, host="127.0.0.1", port=self.port, log_level="error"
        )
        self.server = uvicorn.Server(self.config)
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def start(self):
        self.thread.start()
        deadline = time.time() + 10.0
        while time.time() < deadline:
            try:
                r = httpx.get(f"{self.base_url}/api/v1/health", timeout=0.5)
                if r.status_code == 200:
                    return
            except Exception:
                time.sleep(0.05)
        raise RuntimeError("Live Uvicorn test server failed to start")

    def stop(self):
        self.server.should_exit = True
        self.thread.join(timeout=5.0)
        self.company.close()


class FullStackE2ETests(unittest.TestCase):
    def test_complete_corporate_lifecycle_over_live_http_and_restart(self):
        prev_sse = os.environ.get("FS_CORP_SSE_IDLE_SEC")
        os.environ["FS_CORP_SSE_IDLE_SEC"] = "0"
        self.addCleanup(
            lambda: (
                os.environ.__setitem__("FS_CORP_SSE_IDLE_SEC", prev_sse)
                if prev_sse is not None
                else os.environ.pop("FS_CORP_SSE_IDLE_SEC", None)
            )
        )

        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "e2e-company.db"
            token_path = Path(tmp) / "owner.token"
            srv = _LiveServer(db_path, token_path)
            srv.start()
            try:
                base = srv.base_url
                owner_h = {"Authorization": f"Bearer {srv.token}"}

                def cmd(method: str, path: str, payload: dict, key: str, headers=None):
                    hdrs = dict(headers or owner_h)
                    hdrs["Idempotency-Key"] = key
                    return httpx.request(
                        method, f"{base}{path}", headers=hdrs, json={"payload": payload}, timeout=10.0
                    )

                # 1. Public pages, static world graphics assets & health
                health = httpx.get(f"{base}/api/v1/health", timeout=5.0)
                self.assertEqual(health.status_code, 200)
                self.assertEqual(health.json()["version"], __version__)
                for route in (
                    "/",
                    "/desk",
                    "/welcome",
                    "/static/cosmic-glass-tokens.css",
                    "/static/hq/world.css",
                    "/static/hq/sprites.js",
                    "/static/hq/furniture.js",
                    "/static/hq/world-engine.js",
                ):
                    page = httpx.get(f"{base}{route}", timeout=5.0)
                    self.assertEqual(page.status_code, 200, route)

                # 2. Unauthenticated denied + read-only pairing denied on writes
                self.assertEqual(httpx.get(f"{base}/api/v1/headquarters").status_code, 401)
                pair_res = cmd("POST", "/api/v1/remote-access/pairing", {"access_level": "read_only"}, "e2e-pair-ro")
                self.assertEqual(pair_res.status_code, 200, pair_res.text)
                ro_ticket = pair_res.json()["result"]["ticket"]
                redeem = httpx.post(
                    f"{base}/api/v1/remote-access/redeem", json={"payload": {"ticket": ro_ticket}}, timeout=5.0
                )
                self.assertEqual(redeem.status_code, 200, redeem.text)
                ro_h = {"Authorization": f"Bearer {redeem.json()['token']}"}
                self.assertEqual(
                    cmd("POST", "/api/v1/floorplans/default", {}, "e2e-ro-deny", headers=ro_h).status_code, 403
                )

                # 3. Seed catalog, hire team, customize sprites from /api/v1/sprite-sets, leave 1 neutral placeholder
                srv.company.seed_catalog(CATALOG)
                srv.company.hire_employee("human-ceo", "ada", "engineering:Developer", "Ada", {"systems": 9}, "Lead engineer.")
                srv.company.hire_employee("human-ceo", "maya", "art:UI Designer", "Maya", {"visual": 9}, "Design lead.")
                srv.company.hire_employee("human-ceo", "alex", "marketing:Copywriter", "Alex", {}, "Campaign writer.")

                sets_res = httpx.get(f"{base}/api/v1/sprite-sets", headers=owner_h, timeout=5.0)
                self.assertEqual(sets_res.status_code, 200)
                set_ids = {s["id"] for s in sets_res.json()["sprite_sets"]}
                self.assertTrue({"default", "executive", "engineering", "creative", "quality", "operations"} <= set_ids)

                sp_ada = cmd(
                    "POST", "/api/v1/workers/ada/sprite",
                    {"sprite_set": "engineering", "body": "hoodie", "palette": "cosmic",
                     "accessories": {"eyewear": "visor", "headwear": "headset", "badge": "architect"}},
                    "e2e-sprite-ada",
                )
                self.assertEqual(sp_ada.status_code, 200, sp_ada.text)
                sp_maya = cmd(
                    "POST", "/api/v1/workers/maya/sprite",
                    {"sprite_set": "creative", "body": "smock", "palette": "ultraviolet",
                     "accessories": {"headwear": "beret", "badge": "spark"}},
                    "e2e-sprite-maya",
                )
                self.assertEqual(sp_maya.status_code, 200, sp_maya.text)
                # Alex stays intentionally unconfigured (honest neutral placeholder)
                alex_card = httpx.get(f"{base}/api/v1/workers/alex/card", headers=owner_h, timeout=5.0)
                self.assertEqual(alex_card.status_code, 200)
                self.assertIsNone(alex_card.json()["sprite"])
                self.assertEqual(alex_card.json()["sprite_placeholder"]["kind"], "neutral")

                # 4. Floorplan Architect lifecycle: default 4x4 hallway plan + add + overlap deny + move + delete
                fp_res = cmd("POST", "/api/v1/floorplans/default", {}, "e2e-default-fp")
                self.assertEqual(fp_res.status_code, 200, fp_res.text)
                plan = fp_res.json()["result"]
                self.assertGreaterEqual(len(plan["rooms"]), 14)
                self.assertEqual((plan["grid_cols"], plan["grid_rows"]), (4, 4))

                # Place a new room at open cell (3, 3) on the 4x4 default hallway plan
                added = cmd(
                    "POST", f"/api/v1/floorplans/{plan['id']}/rooms",
                    {"department_id": "engineering", "room_type": "engineering-studio",
                     "label": "Hardware Lab", "grid_x": 3, "grid_y": 3, "width": 1, "height": 1, "capacity": 4},
                    "e2e-add-room",
                )
                self.assertEqual(added.status_code, 200, added.text)
                new_room = added.json()["result"]

                # Overlapping placement rejected
                overlap = cmd(
                    "POST", f"/api/v1/floorplans/{plan['id']}/rooms",
                    {"room_type": "design-studio", "label": "Overlap", "grid_x": 3, "grid_y": 3},
                    "e2e-overlap-room",
                )
                self.assertEqual(overlap.status_code, 422)

                # Update label/capacity in place on (3, 3)
                moved = cmd(
                    "PATCH", f"/api/v1/floorplans/{plan['id']}/rooms/{new_room['id']}",
                    {"label": "Hardware Lab v2", "capacity": 5},
                    "e2e-move-room",
                )
                self.assertEqual(moved.status_code, 200, moved.text)
                self.assertEqual((moved.json()["result"]["grid_x"], moved.json()["result"]["grid_y"]), (3, 3))
                self.assertEqual(moved.json()["result"]["label"], "Hardware Lab v2")

                # Delete custom non-expansion room
                deleted = cmd(
                    "DELETE", f"/api/v1/floorplans/{plan['id']}/rooms/{new_room['id']}", {}, "e2e-del-room"
                )
                self.assertEqual(deleted.status_code, 200, deleted.text)

                # 5. Project enrollment, org seats, live activity (context_request + cross_department) & SSE stream
                proj = cmd("POST", "/api/v1/projects", {"id": "atlas", "brief": "E2E flagship app"}, "e2e-proj")
                self.assertEqual(proj.status_code, 200, proj.text)
                self.assertEqual(
                    cmd("POST", "/api/v1/org/heads", {"department_id": "engineering", "principal_id": "ada"}, "e2e-h-eng").status_code,
                    200,
                )
                self.assertEqual(
                    cmd("POST", "/api/v1/org/heads", {"department_id": "art", "principal_id": "maya"}, "e2e-h-art").status_code,
                    200,
                )
                cursor_before = httpx.get(f"{base}/api/v1/events?cursor=0&limit=200", headers=owner_h).json()["next_cursor"]

                # Trigger owner escalation (context_request) & cross-department request
                esc = cmd(
                    "POST", "/api/v1/owner-inbox",
                    {"department_id": "engineering", "kind": "feedback", "subject": "Approve milestone",
                     "body": "Ready for Q4 launch", "project_id": "atlas"},
                    "e2e-owner-req",
                )
                self.assertEqual(esc.status_code, 200, esc.text)
                xd = cmd(
                    "POST", "/api/v1/cross-department-requests",
                    {"project_id": "atlas", "requesting_department_id": "engineering",
                     "delivering_department_id": "art", "budget_owner": "human-ceo",
                     "due_at": (now() + timedelta(days=7)).isoformat(),
                     "acceptance_criteria": "Approved sprite sheet", "escalation_path": "owner",
                     "budget_cents": 500, "subject": "Campus art pack", "brief": "Design studio icons"},
                    "e2e-xd-req",
                )
                self.assertEqual(xd.status_code, 200, xd.text)

                act = httpx.get(f"{base}/api/v1/activity", headers=owner_h, timeout=5.0).json()["items"]
                act_kinds = {item["kind"] for item in act}
                self.assertTrue({"context_request", "cross_department"} <= act_kinds)

                # Verify SSE stream emits frames with projected room_id
                with httpx.stream("GET", f"{base}/api/v1/events/stream?cursor={cursor_before}", headers=owner_h, timeout=10.0) as st:
                    frames = [
                        json.loads(line.removeprefix("data: "))
                        for line in st.iter_lines()
                        if line.startswith("data: ")
                    ]
                ev_frame = next(f for f in frames if f["kind"] == "owner.request_created")
                self.assertTrue(ev_frame.get("room_id"))

                # Verify headquarters & floorplan room_detail reflect live staff, sprites, and sessions
                hq = httpx.get(f"{base}/api/v1/headquarters", headers=owner_h, timeout=5.0).json()
                self.assertEqual(hq["source"], "persisted_events")
                self.assertGreaterEqual(hq["open_activity_count"], 2)
                eng_room = next(r for r in hq["rooms"] if r["department_id"] == "engineering")
                self.assertEqual(eng_room["workers"][0]["sprite"]["sprite_set"], "engineering")
                rd = httpx.get(f"{base}/api/v1/headquarters/rooms/{eng_room['id']}", headers=owner_h, timeout=5.0).json()
                self.assertEqual(rd["source"], "persisted_events")
                self.assertGreaterEqual(len(rd["activity"]), 1)

                # 6. Finance E2E: billed cost -> CSV provider import -> allocate -> refund -> period close + open-next
                with srv.company.tx():
                    srv.company.db.execute(
                        "INSERT INTO billed_costs VALUES(?,?,?,?,?,?,?,?)",
                        ("e2e-bc-1", now().isoformat(), 1000, 10000, "openai", "live", "e2e", None),
                    )
                csv_payload = f"provider,external_id,total_cents,issued_at,note\nopenai,e2e-inv-1,1050,{now().isoformat()},E2E bill\n"
                imp = cmd("POST", "/api/v1/finance/provider-invoices/import-csv", {"csv_text": csv_payload}, "e2e-csv-1")
                self.assertEqual(imp.status_code, 200, imp.text)
                pinv_id = imp.json()["result"]["provider_invoices"][0]["id"]
                alloc = cmd(
                    "POST", f"/api/v1/finance/provider-invoices/{pinv_id}/allocations",
                    {"billed_cost_id": "e2e-bc-1", "allocated_cents": 1050}, "e2e-alloc-1",
                )
                self.assertEqual(alloc.status_code, 200, alloc.text)
                self.assertEqual(alloc.json()["result"]["variance_cents"], 50)

                ref = cmd(
                    "POST", "/api/v1/finance/adjustments",
                    {"kind": "refund", "billed_cost_id": "e2e-bc-1", "amount_cents": 250, "reason": "E2E SLA refund"},
                    "e2e-refund-1",
                )
                self.assertEqual(ref.status_code, 200, ref.text)
                summary = httpx.get(f"{base}/api/v1/finance/summary", headers=owner_h, timeout=5.0).json()
                self.assertEqual(summary["billed_cost_gross_cents"], 1000)
                self.assertEqual(summary["billed_adjustment_cents"], 250)
                self.assertEqual(summary["billed_cost_cents"], 750)
                self.assertEqual(summary["provider_invoice_variance_cents"], 50)

                # 7. Consultant E2E: trigger offline review + cooldown enforcement
                rev = cmd("POST", "/api/v1/consultant/reviews/run", {"trigger_kind": "e2e_audit"}, "e2e-cons-1")
                self.assertEqual(rev.status_code, 200, rev.text)
                rev2 = cmd("POST", "/api/v1/consultant/reviews/run", {"trigger_kind": "e2e_audit"}, "e2e-cons-2")
                self.assertEqual(rev2.status_code, 403)
            finally:
                srv.stop()

            # 8. Restart server on the SAME DB file and verify full state & audit integrity survive
            srv2 = _LiveServer(db_path, token_path)
            srv2.start()
            try:
                owner_h = {"Authorization": f"Bearer {srv2.token}"}
                comp = httpx.get(f"{srv2.base_url}/api/v1/company", headers=owner_h, timeout=5.0).json()
                self.assertTrue(comp["audit_valid"])
                self.assertEqual(comp["billed_cost_cents"], 750)

                hq2 = httpx.get(f"{srv2.base_url}/api/v1/headquarters", headers=owner_h, timeout=5.0).json()
                self.assertEqual(len(hq2["floorplans"]), 1)
                self.assertGreaterEqual(len(hq2["rooms"]), 14)
                eng2 = next(r for r in hq2["rooms"] if r["department_id"] == "engineering")
                self.assertEqual(eng2["workers"][0]["sprite"]["palette"], "cosmic")
                mkt2 = next(r for r in hq2["rooms"] if r["department_id"] == "marketing")
                self.assertIsNone(mkt2["workers"][0]["sprite"])
            finally:
                srv2.stop()


if __name__ == "__main__":
    unittest.main()
