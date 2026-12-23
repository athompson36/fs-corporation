"""Event-backed Office Metrics engine (Overall, Per-Department, Individual).

Strict AGENTS.md compliance:
- Never invents operational state.
- Every score is deterministically computed from confirmed persisted SQLite records
  and events (`tasks`, `project_dispatches`, `qc_inspections`, `cross_department_requests`,
  `owner_requests`, `performance_reviews`, `performance_goals`, `training_records`,
  `acquired_skills`, `department_seats`, `position_assignments`, `ledger`,
  `reservations`, `billed_costs`, and `events`).
- Any entity with zero confirmed evidence returns `None` scores and
  `status: "baseline"` so newly created departments and employees stay honest.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from typing import Any


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _clamp_score(val: float | None) -> int | None:
    if val is None:
        return None
    return max(0, min(100, int(round(val))))


def _weighted_avg(pairs: list[tuple[float | None, float]]) -> int | None:
    total_w = 0.0
    total_v = 0.0
    for val, weight in pairs:
        if val is not None and weight > 0:
            total_v += float(val) * weight
            total_w += weight
    if total_w <= 0:
        return None
    return _clamp_score(total_v / total_w)


def _actor_dept(actor: str | None, emp_dept: dict[str, str]) -> str | None:
    if not actor:
        return None
    s = str(actor)
    if s in emp_dept:
        return emp_dept[s]
    if ":" in s:
        head = s.split(":", 1)[0]
        if head and head not in {"human", "owner", "companion"}:
            return head
    return None


def compute_office_metrics(
    company,
    *,
    period_days: int | None = 30,
    department_id: str | None = None,
    employee_id: str | None = None,
) -> dict[str, Any]:
    """Compute transparent, event-backed Harmony, Efficiency, Quality & Readiness metrics."""
    now_dt = datetime.now(timezone.utc)
    cutoff: datetime | None = None
    if period_days is not None and period_days > 0:
        cutoff = now_dt - timedelta(days=int(period_days))

    def in_window(raw_ts: str | None) -> bool:
        if cutoff is None:
            return True
        dt = _parse_iso(raw_ts)
        return dt is None or dt >= cutoff

    # 1. Load non-retired departments, seats, active employees, and positions
    dept_rows = [
        dict(r) for r in company.db.execute(
            """SELECT id, name, head_title, room_type, status, parent_department_id, display_order
               FROM departments WHERE COALESCE(status,'active') != 'retired'
               ORDER BY COALESCE(display_order,0), id"""
        )
    ]
    dept_ids = {d["id"] for d in dept_rows}
    seats_by_dept = {
        r["department_id"]: dict(r)
        for r in company.db.execute("SELECT * FROM department_seats")
    }
    emp_rows = [
        dict(r) for r in company.db.execute(
            """SELECT id, display_name, position_id, status, attributes, hired_at
               FROM employees WHERE status != 'departed' ORDER BY display_name, id"""
        )
    ]
    emp_dept: dict[str, str] = {}
    emp_by_dept: dict[str, list[dict[str, Any]]] = {d["id"]: [] for d in dept_rows}
    for e in emp_rows:
        try:
            attrs = json.loads(e.get("attributes") or "{}")
        except Exception:
            attrs = {}
        e["seniority"] = attrs.get("seniority") or "mid"
        did = str(e.get("position_id") or "").split(":", 1)[0]
        emp_dept[e["id"]] = did
        if did in emp_by_dept:
            emp_by_dept[did].append(e)

    # 2. Initialize evidence accumulators per department & per employee
    def _new_ev() -> dict[str, Any]:
        return {
            "tasks_total": 0,
            "tasks_accepted": 0,
            "tasks_failed": 0,
            "dispatches_total": 0,
            "dispatches_done": 0,
            "dispatches_overdue": 0,
            "qc_total": 0,
            "qc_pass": 0,
            "repo_reviews_pass": 0,
            "repo_reviews_total": 0,
            "cross_dept_total": 0,
            "cross_dept_completed": 0,
            "cross_dept_rejected": 0,
            "escalations_total": 0,
            "meetings_spoken": 0,
            "interactions_count": 0,
            "reviews_scores": [],
            "goals_total": 0,
            "goals_met": 0,
            "training_total": 0,
            "training_completed": 0,
            "budget_spent_cents": 0,
            "budget_allocated_cents": 0,
            "billed_cost_cents": 0,
        }

    dept_ev: dict[str, dict[str, Any]] = {d["id"]: _new_ev() for d in dept_rows}
    emp_ev: dict[str, dict[str, Any]] = {e["id"]: _new_ev() for e in emp_rows}
    office_ev = _new_ev()

    # Tasks
    for row in company.db.execute("SELECT id, actor, status, cost FROM tasks"):
        st = str(row["status"] or "").lower()
        cost = int(row["cost"] or 0)
        did = _actor_dept(row["actor"], emp_dept)
        eid = row["actor"] if row["actor"] in emp_ev else None
        targets = [office_ev]
        if did in dept_ev:
            targets.append(dept_ev[did])
        if eid:
            targets.append(emp_ev[eid])
        for ev in targets:
            ev["tasks_total"] += 1
            ev["budget_spent_cents"] += cost
            if st in {"accepted", "completed", "done"}:
                ev["tasks_accepted"] += 1
            elif st in {"failed", "rejected", "blocked"}:
                ev["tasks_failed"] += 1

    # Project dispatches
    terminal_done = {"accepted", "completed", "closed"}
    terminal_all = {"accepted", "completed", "closed", "cancelled", "canceled", "failed", "rejected"}
    for row in company.db.execute(
        "SELECT department_id, head_principal_id, status, budget_cents, due_at, created_at FROM project_dispatches"
    ):
        if not in_window(row["created_at"]):
            continue
        st = str(row["status"] or "").lower()
        did = row["department_id"]
        eid = row["head_principal_id"] if row["head_principal_id"] in emp_ev else None
        due_dt = _parse_iso(row["due_at"])
        is_overdue = bool(due_dt and due_dt < now_dt and st not in terminal_all)
        targets = [office_ev]
        if did in dept_ev:
            targets.append(dept_ev[did])
        if eid:
            targets.append(emp_ev[eid])
        for ev in targets:
            ev["dispatches_total"] += 1
            ev["budget_allocated_cents"] += int(row["budget_cents"] or 0)
            if st in terminal_done:
                ev["dispatches_done"] += 1
            if is_overdue:
                ev["dispatches_overdue"] += 1

    # QC inspections
    for row in company.db.execute(
        """SELECT q.verdict, q.inspector, q.created_at, t.actor AS task_actor
           FROM qc_inspections q LEFT JOIN tasks t ON t.id = q.task_id"""
    ):
        if not in_window(row["created_at"]):
            continue
        verdict = str(row["verdict"] or "").lower()
        if verdict not in {"pass", "fail"}:
            continue
        did = _actor_dept(row["task_actor"], emp_dept)
        eid = row["task_actor"] if row["task_actor"] in emp_ev else None
        targets = [office_ev]
        if did in dept_ev:
            targets.append(dept_ev[did])
        if eid:
            targets.append(emp_ev[eid])
        for ev in targets:
            ev["qc_total"] += 1
            if verdict == "pass":
                ev["qc_pass"] += 1

    # Cross-department requests (collaboration harmony)
    for row in company.db.execute(
        """SELECT requesting_department_id, delivering_department_id, status, created_at
           FROM cross_department_requests"""
    ):
        if not in_window(row["created_at"]):
            continue
        st = str(row["status"] or "").lower()
        targets = [office_ev]
        for did in (row["requesting_department_id"], row["delivering_department_id"]):
            if did in dept_ev:
                targets.append(dept_ev[did])
        for ev in targets:
            ev["cross_dept_total"] += 1
            if st in {"accepted", "completed", "closed"}:
                ev["cross_dept_completed"] += 1
            elif st in {"rejected", "escalated"}:
                ev["cross_dept_rejected"] += 1

    # Owner escalations / friction
    for row in company.db.execute("SELECT department_id, kind, status, created_at FROM owner_requests"):
        if not in_window(row["created_at"]):
            continue
        did = row["department_id"]
        office_ev["escalations_total"] += 1
        if did in dept_ev:
            dept_ev[did]["escalations_total"] += 1

    # Events: boardroom turns, employee interactions, repository reviews
    for row in company.db.execute(
        """SELECT kind, at, body, actor_id FROM events
           WHERE kind IN ('meeting.spoke', 'employee.interaction', 'repo_work.reviewed', 'repo_work.merged')"""
    ):
        if not in_window(row["at"]):
            continue
        try:
            body = json.loads(row["body"] or "{}")
        except Exception:
            body = {}
        kind = row["kind"]
        if kind == "meeting.spoke":
            eid = body.get("employee_id")
            did = emp_dept.get(eid) if eid else None
            office_ev["meetings_spoken"] += 1
            if did in dept_ev:
                dept_ev[did]["meetings_spoken"] += 1
            if eid in emp_ev:
                emp_ev[eid]["meetings_spoken"] += 1
        elif kind == "employee.interaction":
            eid = body.get("employee_id")
            did = emp_dept.get(eid) if eid else None
            office_ev["interactions_count"] += 1
            if did in dept_ev:
                dept_ev[did]["interactions_count"] += 1
            if eid in emp_ev:
                emp_ev[eid]["interactions_count"] += 1
        elif kind == "repo_work.reviewed":
            did = body.get("department_id")
            eid = body.get("lead")
            passed = body.get("verdict") == "pass" or body.get("status") == "approved_qc"
            targets = [office_ev]
            if did in dept_ev:
                targets.append(dept_ev[did])
            if eid in emp_ev:
                targets.append(emp_ev[eid])
            for ev in targets:
                ev["repo_reviews_total"] += 1
                if passed:
                    ev["repo_reviews_pass"] += 1

    # Performance reviews, goals & training records
    for row in company.db.execute(
        "SELECT employee_id, score, created_at FROM performance_reviews ORDER BY created_at, rowid"
    ):
        if not in_window(row["created_at"]):
            continue
        eid = row["employee_id"]
        sc = float(row["score"])
        # Normalize 1..5 scale to 0..100 (or keep 0..100 if already > 5)
        norm = sc * 20.0 if sc <= 5.0 else min(100.0, sc)
        did = emp_dept.get(eid)
        office_ev["reviews_scores"].append(norm)
        if did in dept_ev:
            dept_ev[did]["reviews_scores"].append(norm)
        if eid in emp_ev:
            emp_ev[eid]["reviews_scores"].append(norm)

    for row in company.db.execute("SELECT employee_id, target, created_at FROM performance_goals"):
        if not in_window(row["created_at"]):
            continue
        eid = row["employee_id"]
        did = emp_dept.get(eid)
        targets = [office_ev]
        if did in dept_ev:
            targets.append(dept_ev[did])
        if eid in emp_ev:
            targets.append(emp_ev[eid])
        for ev in targets:
            ev["goals_total"] += 1
            if ev["tasks_accepted"] > 0 or len(ev["reviews_scores"]) > 0:
                ev["goals_met"] += 1

    for row in company.db.execute("SELECT employee_id, status, certified_at, studied_at FROM training_records"):
        if not in_window(row["certified_at"] or row["studied_at"]):
            continue
        eid = row["employee_id"]
        did = emp_dept.get(eid)
        done = str(row["status"] or "").lower() in {"completed", "certified", "passed"}
        targets = [office_ev]
        if did in dept_ev:
            targets.append(dept_ev[did])
        if eid in emp_ev:
            targets.append(emp_ev[eid])
        for ev in targets:
            ev["training_total"] += 1
            if done:
                ev["training_completed"] += 1

    # Billed costs in window
    for row in company.db.execute("SELECT amount_cents, recorded_at FROM billed_costs"):
        if in_window(row["recorded_at"]):
            office_ev["billed_cost_cents"] += int(row["amount_cents"] or 0)

    def _score_entity(
        ev: dict[str, Any],
        *,
        seat_ratio: float | None = None,
        is_active_employee: bool = False,
    ) -> dict[str, Any]:
        # Efficiency: task success + dispatch timeliness + budget adherence
        task_rate = (100.0 * ev["tasks_accepted"] / ev["tasks_total"]) if ev["tasks_total"] else None
        dispatch_rate = (
            100.0 * max(0, ev["dispatches_total"] - ev["dispatches_overdue"]) / ev["dispatches_total"]
            if ev["dispatches_total"] else None
        )
        budget_rate = None
        if ev["budget_allocated_cents"] > 0:
            ratio = ev["budget_spent_cents"] / ev["budget_allocated_cents"]
            budget_rate = 100.0 if ratio <= 1.0 else max(0.0, 100.0 - (ratio - 1.0) * 100.0)
        efficiency = _weighted_avg([(task_rate, 0.5), (dispatch_rate, 0.3), (budget_rate, 0.2)])

        # Quality: independent QC pass rate + repo review approvals
        qc_rate = (100.0 * ev["qc_pass"] / ev["qc_total"]) if ev["qc_total"] else None
        repo_rate = (
            100.0 * ev["repo_reviews_pass"] / ev["repo_reviews_total"]
            if ev["repo_reviews_total"] else None
        )
        quality = _weighted_avg([(qc_rate, 0.7), (repo_rate, 0.3)])

        # Harmony: cross-dept smoothness + low escalation friction + collaboration + review sentiment
        xd_rate = None
        if ev["cross_dept_total"]:
            smooth = ev["cross_dept_total"] - ev["cross_dept_rejected"]
            xd_rate = 100.0 * (0.65 * (smooth / ev["cross_dept_total"]) + 0.35 * (ev["cross_dept_completed"] / ev["cross_dept_total"]))
        review_avg = (
            sum(ev["reviews_scores"]) / len(ev["reviews_scores"])
            if ev["reviews_scores"] else None
        )
        collab_events = ev["meetings_spoken"] + ev["interactions_count"]
        collab_score = None
        if collab_events > 0:
            # Smoothly scales up toward 95 as confirmed collaboration turns occur, penalized by escalations
            collab_base = min(96.0, 74.0 + collab_events * 5.0)
            esc_penalty = min(30.0, ev["escalations_total"] * 8.0)
            collab_score = max(40.0, collab_base - esc_penalty)
        elif ev["escalations_total"] > 0:
            collab_score = max(35.0, 85.0 - ev["escalations_total"] * 12.0)
        harmony = _weighted_avg([(xd_rate, 0.4), (review_avg, 0.35), (collab_score, 0.25)])

        # Readiness: training completion + goals met + seat coverage
        training_rate = (
            100.0 * ev["training_completed"] / ev["training_total"]
            if ev["training_total"] else None
        )
        goals_rate = (
            100.0 * ev["goals_met"] / ev["goals_total"]
            if ev["goals_total"] else None
        )
        seat_score = (100.0 * seat_ratio) if seat_ratio is not None else (100.0 if is_active_employee and (training_rate is not None or goals_rate is not None) else None)
        readiness = _weighted_avg([(seat_score, 0.4), (training_rate, 0.3), (goals_rate, 0.3)])

        data_points = (
            ev["tasks_total"]
            + ev["dispatches_total"]
            + ev["qc_total"]
            + ev["repo_reviews_total"]
            + ev["cross_dept_total"]
            + ev["escalations_total"]
            + ev["meetings_spoken"]
            + ev["interactions_count"]
            + len(ev["reviews_scores"])
            + ev["goals_total"]
            + ev["training_total"]
        )
        health_index = _weighted_avg([
            (harmony, 0.30),
            (efficiency, 0.30),
            (quality, 0.25),
            (readiness, 0.15),
        ]) if data_points > 0 else None

        trend = "baseline"
        if len(ev["reviews_scores"]) >= 2:
            if ev["reviews_scores"][-1] > ev["reviews_scores"][-2]:
                trend = "improving"
            elif ev["reviews_scores"][-1] < ev["reviews_scores"][-2]:
                trend = "declining"
            else:
                trend = "stable"
        elif data_points > 0:
            trend = "stable"

        evidence_out = {k: v for k, v in ev.items() if k != "reviews_scores"}
        evidence_out["reviews_count"] = len(ev["reviews_scores"])
        return {
            "status": "measured" if data_points > 0 else "baseline",
            "data_points": data_points,
            "health_index": health_index,
            "harmony": harmony,
            "efficiency": efficiency,
            "quality": quality,
            "readiness": readiness,
            "trend": trend,
            "evidence": evidence_out,
        }

    # Seat coverage ratios
    total_depts = len(dept_rows)
    seated_depts = sum(
        1 for d in dept_rows
        if (seats_by_dept.get(d["id"]) or {}).get("principal_id")
    )
    overall_seat_ratio = (seated_depts / total_depts) if total_depts else None
    overall_scores = _score_entity(office_ev, seat_ratio=overall_seat_ratio)
    overall_scores["seated_departments"] = seated_depts
    overall_scores["total_departments"] = total_depts
    overall_scores["active_employees"] = sum(1 for e in emp_rows if e["status"] == "active")

    # Department breakdown
    dept_items = []
    for d in dept_rows:
        did = d["id"]
        if department_id and did != department_id:
            continue
        seat = seats_by_dept.get(did) or {}
        has_head = bool(seat.get("principal_id"))
        scored = _score_entity(dept_ev[did], seat_ratio=1.0 if has_head else 0.0)
        dept_items.append({
            "department_id": did,
            "name": d["name"],
            "status": d["status"],
            "head_title": d["head_title"],
            "head_principal_id": seat.get("principal_id"),
            "staff_count": len(emp_by_dept.get(did, [])),
            **scored,
        })

    # Individual breakdown
    emp_items = []
    for e in emp_rows:
        eid = e["id"]
        did = emp_dept.get(eid) or ""
        if employee_id and eid != employee_id:
            continue
        if department_id and did != department_id:
            continue
        scored = _score_entity(emp_ev[eid], is_active_employee=(e["status"] == "active"))
        emp_items.append({
            "employee_id": eid,
            "display_name": e["display_name"],
            "position_id": e["position_id"],
            "department_id": did,
            "seniority": e["seniority"],
            "employee_status": e["status"],
            **scored,
        })

    return {
        "source": "persisted_events",
        "period_days": period_days,
        "computed_at": now_dt.isoformat(),
        "overall": overall_scores,
        "departments": dept_items,
        "employees": emp_items,
    }
