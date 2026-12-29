"""End-to-end tests for job locked items & prompt fulfillment, hideable 3D Right-now list,
one-click fill-all-open-positions, and Investment departments / paper-trading / PoC-gated
real-money broker & crypto wallet connectors (ADR-095)."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from company.core import Company
from company.investments import refresh_market_quotes
from company.local_secrets import set_local_secret
from company.migrate import HEAD_REVISION, ensure_migrations
from company.service import DESK_HTML, create_app

ROOT = Path(__file__).resolve().parents[1]
HQ = ROOT / "assets" / "hq"
PHONE = ROOT / "companion" / "src" / "phone"


class JobLocksHiringAndInvestmentsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name)
        self.db_path = self.data_dir / "company.db"
        self.c = Company(str(self.db_path), ceo="owner")
        self.c.bootstrap_starter_workspace("owner")
        self.c.register_identity("owner", "owner", "owner-tok", ["*"])
        self.c.register_identity("reader", "service", "read-tok", ["company.read", "organization.read"])
        self.app = create_app(self.c)
        self.client = TestClient(self.app)
        self.hdr = {"Authorization": "Bearer owner-tok"}
        self.ro_hdr = {"Authorization": "Bearer read-tok"}

    def tearDown(self):
        self.c.close()
        self.tmp.cleanup()

    def _post(self, path: str, payload: dict, key: str, headers=None):
        return self.client.post(
            path,
            headers={**(headers or self.hdr), "Idempotency-Key": key},
            json={"payload": payload},
        )

    # ---------------------------------------------------------------- 1. Migration 0033
    def test_migration_0033_investments_reaches_head(self):
        with tempfile.TemporaryDirectory() as td:
            p = str(Path(td) / "mig.db")
            rev = ensure_migrations(p)
            self.assertEqual(rev, "0033_investments")
            self.assertEqual(HEAD_REVISION, "0033_investments")
            c2 = Company(p)
            try:
                tables = {
                    r[0]
                    for r in c2.db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                }
                for tbl in (
                    "investment_portfolios",
                    "investment_positions",
                    "investment_trades",
                    "investment_price_ticks",
                    "investment_snapshots",
                    "investment_learnings",
                    "investment_connectors",
                ):
                    self.assertIn(tbl, tables)
            finally:
                c2.close()

    # ---------------------------------------------------------------- 2. Locked Items & Inline Correction + Prompt Fulfillment
    def test_locked_items_inline_correction_and_appoint_head_unblocks_dispatch(self):
        # Enroll a hardware project with vacant engineering head & no policy grant
        hw = self._post(
            "/api/v1/projects",
            {"id": "birdhouse-cam", "brief": "ESP32 birdhouse camera", "domain": "hardware", "platform": "esp32"},
            "hw-enr-1",
        )
        self.assertEqual(hw.status_code, 200, hw.text)

        # Dispatch to vacant engineering department -> blocked_vacant_head
        disp = self._post(
            "/api/v1/projects/birdhouse-cam/dispatch-brief",
            {
                "brief": "Build ESP32 firmware",
                "acceptance_criteria": "Captures clear bird photo",
                "department_budgets": {"engineering": 300},
            },
            "hw-disp-1",
        )
        self.assertEqual(disp.status_code, 200, disp.text)

        # Inspect locks: must detect vacant head, missing policy grant, hardware skill gaps
        locks_res = self.client.get("/api/v1/projects/birdhouse-cam/locks", headers=self.hdr)
        self.assertEqual(locks_res.status_code, 200, locks_res.text)
        locks = locks_res.json()["locks"]
        kinds = {l["kind"] for l in locks}
        self.assertIn("vacant_department_head", kinds)
        self.assertIn("missing_policy_grant", kinds)
        self.assertIn("project_skill_gap", kinds)

        # Read-only cannot fix locks
        denied = self._post(
            "/api/v1/projects/birdhouse-cam/locks/fix",
            {"fix_action": "staff_department_head", "params": {"department_id": "engineering"}},
            "lock-ro-1",
            headers=self.ro_hdr,
        )
        self.assertEqual(denied.status_code, 403)

        # Fix vacant head directly from locked item page -> must ALSO unblock blocked_vacant_head -> queued_for_head!
        fix_head = self._post(
            "/api/v1/projects/birdhouse-cam/locks/fix",
            {"lock_id": "lock-vacant-head-engineering", "fix_action": "staff_department_head", "params": {"department_id": "engineering"}},
            "fix-head-1",
        )
        self.assertEqual(fix_head.status_code, 200, fix_head.text)
        disp_row = self.c.db.execute(
            "SELECT status, head_principal_id FROM project_dispatches WHERE project_id='birdhouse-cam'"
        ).fetchone()
        self.assertEqual(disp_row["status"], "queued_for_head")
        self.assertIsNotNone(disp_row["head_principal_id"])

        # Fix policy grant with custom edited budget from locked item page
        fix_pol = self._post(
            "/api/v1/projects/birdhouse-cam/locks/fix",
            {"fix_action": "grant_policy", "params": {"budget_usd": 75.0, "per_action_usd": 20.0}},
            "fix-pol-1",
        )
        self.assertEqual(fix_pol.status_code, 200, fix_pol.text)

        # Fix all hardware skills via study + independent certification
        fix_skills = self._post(
            "/api/v1/projects/birdhouse-cam/locks/fix",
            {"fix_action": "fulfill_project_skills", "params": {"study_summary": "Studied ESP-IDF and GPIO references."}},
            "fix-skills-1",
        )
        self.assertEqual(fix_skills.status_code, 200, fix_skills.text)
        self.assertEqual(self.c.project_skill_gaps("birdhouse-cam"), [])

        # Assign waiting dispatch, run queued tasks, run independent QC (distinct from CEO and producer!), and accept
        locks_now = self.client.get("/api/v1/projects/birdhouse-cam/locks", headers=self.hdr).json()["locks"]
        disp_lock = next(l for l in locks_now if l["kind"] == "dispatch_waiting_head")
        r_assign = self._post(
            "/api/v1/projects/birdhouse-cam/locks/fix",
            {"lock_id": disp_lock["id"], "fix_action": "assign_dispatch", "params": {"cost_usd": 1.50, "action": "draft"}},
            "fix-assign-1",
        )
        self.assertEqual(r_assign.status_code, 200, r_assign.text)

        r_run = self._post(
            "/api/v1/projects/birdhouse-cam/locks/fix",
            {"fix_action": "run_queued_tasks", "params": {"use_live_model": False}},
            "fix-run-1",
        )
        self.assertEqual(r_run.status_code, 200, r_run.text)

        # Request independent QC check
        task_row = self.c.db.execute("SELECT id, actor FROM tasks WHERE project='birdhouse-cam' LIMIT 1").fetchone()
        self.assertIsNotNone(task_row)
        r_qc = self._post(
            f"/api/v1/tasks/{task_row['id']}/request-qc",
            {"use_live_model": False},
            "fix-qc-1",
        )
        self.assertEqual(r_qc.status_code, 200, r_qc.text)
        qc_res = r_qc.json()["result"]
        self.assertEqual(qc_res["verdict"], "pass")
        self.assertNotEqual(qc_res["inspector"], "owner")
        self.assertNotEqual(qc_res["inspector"], task_row["actor"])

        # Accept deliverable -> 0 locked items remain!
        r_acc = self._post(
            "/api/v1/projects/birdhouse-cam/locks/fix",
            {"fix_action": "accept_deliverable", "params": {"task_id": task_row["id"]}},
            "fix-acc-1",
        )
        self.assertEqual(r_acc.status_code, 200, r_acc.text)
        final_locks = self.client.get("/api/v1/projects/birdhouse-cam/locks", headers=self.hdr).json()
        self.assertEqual(final_locks["locked_count"], 0)
        self.assertTrue(final_locks["completed"])

    def test_text_prompt_fulfills_all_locked_items_new_and_existing_job(self):
        # Paused company must fail closed when auto_resume is False
        self.c.pause("owner", True)
        paused_res = self._post(
            "/api/v1/projects/fulfill-prompt",
            {"prompt": "Build an ESP32 greenhouse monitor", "use_live_model": False},
            "prompt-paused-1",
        )
        self.assertEqual(paused_res.status_code, 403)
        # Explicit auto_resume=True resumes cleanly under owner authority
        res = self._post(
            "/api/v1/projects/fulfill-prompt",
            {"prompt": "Build an ESP32 greenhouse sensor board", "use_live_model": False, "auto_resume": True, "auto_accept": False},
            "prompt-new-1",
        )
        self.assertEqual(res.status_code, 200, res.text)
        out = res.json()["result"]
        self.assertTrue(out["ok"])
        self.assertEqual(out["blocker_count"], 0)
        self.assertGreaterEqual(out["executed_count"], 1)
        self.assertGreaterEqual(out["qc_inspected_count"], 1)
        # Only non-blocker item left is owner final acceptance (since auto_accept=False)
        self.assertTrue(all(l["kind"] == "ready_for_acceptance" for l in out["locks"]))

        # Running prompt with auto_accept=True finishes the project completely (0 locks)
        res2 = self._post(
            f"/api/v1/projects/{out['project_id']}/fulfill-prompt",
            {"prompt": "Accept the finished deliverable", "use_live_model": False, "auto_accept": True},
            "prompt-acc-1",
        )
        self.assertEqual(res2.status_code, 200, res2.text)
        self.assertEqual(res2.json()["result"]["locks_after"], 0)

    # ---------------------------------------------------------------- 3. Fill All Open Positions
    def test_fill_all_open_positions_and_certify_onboarding(self):
        openings_before = self.client.get("/api/v1/recruiting/openings", headers=self.hdr).json()
        self.assertGreater(openings_before["vacant_count"], 14)

        # Read-only fails closed
        ro = self._post("/api/v1/recruiting/fill-all-open-positions", {}, "fill-ro-1", headers=self.ro_hdr)
        self.assertEqual(ro.status_code, 403)

        # Per-department fill first (engineering)
        eng = self._post(
            "/api/v1/recruiting/fill-all-open-positions",
            {"department_id": "engineering", "use_ai": False, "auto_certify_onboarding": True},
            "fill-eng-1",
        )
        self.assertEqual(eng.status_code, 200, eng.text)
        eng_out = eng.json()["result"]
        self.assertGreaterEqual(eng_out["hired_count"], 4)
        self.assertEqual(eng_out["heads_filled"], 1)

        # Fill ALL remaining open positions across the entire corporation in one call
        all_res = self._post(
            "/api/v1/recruiting/fill-all-open-positions",
            {"use_ai": False, "auto_certify_onboarding": True},
            "fill-all-1",
        )
        self.assertEqual(all_res.status_code, 200, all_res.text)
        out = all_res.json()["result"]
        self.assertEqual(out["remaining_vacant_count"], 0)
        self.assertGreater(out["hired_count"], 20)

        # Verify every newly hired employee has ZERO overdue onboarding training (immediately ready to work!)
        for h in out["hired"][:10]:
            self.assertEqual(self.c.training_due(h["employee_id"]), [])

        # Second call is cleanly idempotent
        again = self._post(
            "/api/v1/recruiting/fill-all-open-positions",
            {"use_ai": False},
            "fill-all-2",
        )
        self.assertEqual(again.status_code, 200)
        self.assertTrue(again.json()["result"]["already_staffed"])
        self.assertEqual(again.json()["result"]["hired_count"], 0)

    # ---------------------------------------------------------------- 4. Investments, Charts, Trending, Paper Learning & PoC-Gated Live Connectors
    def test_investment_departments_paper_trading_trending_learning_and_poc_live_gates(self):
        # 1. Activate & staff Investment Research, Portfolio Strategy, and Investment Risk
        act = self._post(
            "/api/v1/investments/departments/activate",
            {"staff_team": True, "place_rooms": True},
            "inv-act-1",
        )
        self.assertEqual(act.status_code, 200, act.text)
        act_out = act.json()["result"]
        self.assertEqual(len(act_out["departments"]), 3)
        self.assertGreaterEqual(act_out["staffed_count"], 6)

        # 2. Propose a pretend-money portfolio ($100,000 paper cash)
        prop = self._post(
            "/api/v1/investments/portfolios/propose",
            {
                "name": "Market Learning Fund",
                "strategy_thesis": "Learn stocks, ETFs, and crypto regimes with pretend money.",
                "risk_profile": "balanced",
                "asset_focus": "mixed",
                "starting_cash_usd": 100000,
                "use_live_model": False,
            },
            "inv-prop-1",
        )
        self.assertEqual(prop.status_code, 200, prop.text)
        port_data = prop.json()["result"]
        pid = port_data["portfolio"]["id"]
        self.assertEqual(port_data["portfolio"]["mode"], "paper")
        self.assertEqual(port_data["portfolio"]["status"], "proposed")
        self.assertEqual(port_data["metrics"]["starting_cash_cents"], 10_000_000)

        # 3. Approve & fund initial paper allocation
        fund = self._post(
            f"/api/v1/investments/portfolios/{pid}/approve-paper",
            {"fetch_live_quotes": False},
            "inv-fund-1",
        )
        self.assertEqual(fund.status_code, 200, fund.text)
        funded = fund.json()["result"]
        self.assertEqual(funded["portfolio"]["status"], "active")
        self.assertGreater(funded["metrics"]["holdings_value_cents"], 0)
        self.assertEqual(
            funded["metrics"]["cash_cents"] + funded["metrics"]["holdings_value_cents"],
            funded["metrics"]["total_value_cents"],
        )

        # 4. Trend real-time values via injected live quote fetcher + manual quotes -> grows snapshot series & sparklines
        def fake_fetcher(syms):
            prices = {"SPY": 60500, "QQQ": 52500, "NVDA": 14900, "AAPL": 24400, "BTC-USD": 9850000}
            return {
                s: {
                    "symbol": s,
                    "price_cents": prices.get(s, 10500),
                    "source": "yahoo_finance" if not s.endswith("-USD") else "coingecko",
                    "source_url": f"https://example.test/quote/{s}",
                    "observed_at": "2026-12-28T17:00:00+00:00",
                }
                for s in syms
            }

        q_res = refresh_market_quotes(self.c, "owner", portfolio_id=pid, fetcher=fake_fetcher)
        self.assertGreaterEqual(q_res["updated_count"], 4)

        # Record 3 additional trending points cleanly via API
        for idx, (nvda_p, btc_p) in enumerate([(151.0, 99200.0), (153.5, 100500.0), (155.0, 101800.0)], start=1):
            mq = self._post(
                "/api/v1/investments/quotes/manual",
                {
                    "portfolio_id": pid,
                    "source": "manual",
                    "quotes": [
                        {"symbol": "NVDA", "price_usd": nvda_p},
                        {"symbol": "BTC-USD", "price_usd": btc_p},
                    ],
                },
                f"inv-mq-{idx}",
            )
            self.assertEqual(mq.status_code, 200, mq.text)

        # 5. Execute a pretend-money buy trade + verify overspend fails closed
        tr = self._post(
            f"/api/v1/investments/portfolios/{pid}/paper-trade",
            {"symbol": "NVDA", "side": "buy", "notional_usd": 1000, "rationale": "Add on momentum"},
            "inv-tr-1",
        )
        self.assertEqual(tr.status_code, 200, tr.text)
        overspend = self._post(
            f"/api/v1/investments/portfolios/{pid}/paper-trade",
            {"symbol": "NVDA", "side": "buy", "notional_usd": 9999999},
            "inv-tr-over",
        )
        self.assertEqual(overspend.status_code, 422)

        # 6. Run Market Learning & Refinement review
        ref = self._post(
            f"/api/v1/investments/portfolios/{pid}/refine",
            {"notes": "Crypto & AI leaders drove positive alpha; keep cash buffer near 8%.", "use_live_model": False},
            "inv-ref-1",
        )
        self.assertEqual(ref.status_code, 200, ref.text)
        self.assertGreaterEqual(len(ref.json()["result"]["portfolio"]["learnings"]), 1)

        # 7. Security: cannot store secrets in connector SQLite config
        bad_cfg = self._post(
            "/api/v1/investments/connectors/etrade/configure",
            {"enabled": True, "environment": "sandbox", "config": {"consumer_secret": "leaked-secret"}},
            "inv-conn-bad",
        )
        self.assertEqual(bad_cfg.status_code, 403)

        # 8. Security: cannot promote to live BEFORE Risk review & QC audit pass
        premature = self._post(
            f"/api/v1/investments/portfolios/{pid}/promote-live",
            {"connector_id": "etrade"},
            "inv-prom-early",
        )
        self.assertEqual(premature.status_code, 403)

        # Pass Investment Risk review + Independent QC audit
        self.assertEqual(self._post(f"/api/v1/investments/portfolios/{pid}/risk-review", {}, "inv-risk-1").status_code, 200)
        self.assertEqual(self._post(f"/api/v1/investments/portfolios/{pid}/qc-audit", {}, "inv-qc-1").status_code, 200)

        # Still fails closed because E*TRADE credentials are NOT in 0600 vault!
        no_keys = self._post(
            f"/api/v1/investments/portfolios/{pid}/promote-live",
            {"connector_id": "etrade"},
            "inv-prom-nokeys",
        )
        self.assertEqual(no_keys.status_code, 403)

        # Configure E*TRADE non-secret limits & add vault credentials strictly in 0600 secrets.env
        cfg_ok = self._post(
            "/api/v1/investments/connectors/etrade/configure",
            {
                "enabled": True,
                "environment": "sandbox",
                "max_order_usd": 250,
                "daily_limit_usd": 500,
                "config": {"account_label": "Andrew E*TRADE Sandbox"},
            },
            "inv-conn-ok",
        )
        self.assertEqual(cfg_ok.status_code, 200, cfg_ok.text)

        with mock.patch.dict(os.environ, {"FS_CORP_LIVE_TRADING_ENABLED": "false"}, clear=False):
            set_local_secret(self.data_dir, "ETRADE_CONSUMER_KEY", "test-key-1234")
            set_local_secret(self.data_dir, "ETRADE_CONSUMER_SECRET", "test-sec-1234")
            set_local_secret(self.data_dir, "ETRADE_OAUTH_TOKEN", "test-tok-1234")
            set_local_secret(self.data_dir, "ETRADE_OAUTH_TOKEN_SECRET", "test-tsec-1234")

            # Now PoC graduation succeeds!
            prom = self._post(
                f"/api/v1/investments/portfolios/{pid}/promote-live",
                {"connector_id": "etrade"},
                "inv-prom-ok",
            )
            self.assertEqual(prom.status_code, 200, prom.text)
            self.assertEqual(prom.json()["result"]["portfolio"]["mode"], "live")
            self.assertEqual(prom.json()["result"]["portfolio"]["poc_status"], "approved_for_live")

            # Live order exceeding per-order $250 cap fails closed!
            too_big = self._post(
                f"/api/v1/investments/portfolios/{pid}/live-orders",
                {"connector_id": "etrade", "symbol": "SPY", "side": "buy", "notional_usd": 300, "rationale": "Over cap"},
                "inv-live-big",
            )
            self.assertEqual(too_big.status_code, 403)

            # Bounded live order queues for explicit owner approval
            ok_ord = self._post(
                f"/api/v1/investments/portfolios/{pid}/live-orders",
                {"connector_id": "etrade", "symbol": "SPY", "side": "buy", "notional_usd": 100, "rationale": "Bounded pilot"},
                "inv-live-ok",
            )
            self.assertEqual(ok_ord.status_code, 200, ok_ord.text)
            live_tid = ok_ord.json()["result"]["trade_id"]

            # Live approval fails closed when FS_CORP_LIVE_TRADING_ENABLED is not true!
            live_blocked = self._post(
                f"/api/v1/investments/live-orders/{live_tid}/decide",
                {"decision": "approved"},
                "inv-live-app",
            )
            self.assertEqual(live_blocked.status_code, 403)

            # Owner can cleanly reject the pending live order
            live_rej = self._post(
                f"/api/v1/investments/live-orders/{live_tid}/decide",
                {"decision": "rejected", "reason": "Stay on paper longer"},
                "inv-live-rej",
            )
            self.assertEqual(live_rej.status_code, 200, live_rej.text)

    # ---------------------------------------------------------------- 5. UI Surface & Hideable "Right now" List Checks
    def test_desk_and_phone_ui_controls_present(self):
        pages = (HQ / "app-pages.js").read_text(encoding="utf-8")
        inv = (HQ / "app-investments.js").read_text(encoding="utf-8")
        phone = (PHONE / "Pages.tsx").read_text(encoding="utf-8")

        # Hideable "Right now" list on 3D floor plan & Phone Office
        self.assertIn("fs_office_now_hidden", pages)
        self.assertIn('id="fs-office-now"', pages)
        self.assertIn("acts.toggleNow", pages)
        self.assertIn("fs_phone_now_hidden", phone)

        # Locked items page & prompt fulfillment UI
        self.assertIn("projects/locks", pages)
        self.assertIn("fulfill-prompt", pages)
        self.assertIn("locks/fix", pages)
        self.assertIn("request-qc", pages)
        self.assertIn("complete-and-certify", pages)

        # Fill all open positions UI
        self.assertIn("recruiting/fill-all-open-positions", pages)
        self.assertIn("acts.fillAllOpen", pages)
        self.assertIn("fillAllOpenPositions", phone)

        # Investment Studio SVG charts & broker/wallet UI loaded on Desk
        self.assertIn('src="/static/hq/app-investments.js"', DESK_HTML)
        self.assertIn("renderTrendSvg", inv)
        self.assertIn("renderDonutSvg", inv)
        self.assertIn("renderPerfBars", inv)
        self.assertIn("renderSparklineSvg", inv)
        self.assertIn("E*TRADE", inv)


if __name__ == "__main__":
    unittest.main()
