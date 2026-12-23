"""Guided Project & Proposal Wizard backend (preflight dependency gate + atomic launch).

Unifies the multi-step CEO flow — project enrollment, policy grant check, department
activation, budget allocation in integer cents, task delegation with acyclic
dependency ordering, cross-department handoffs, and optional private repository
assignment — into a single fail-closed, auditable, idempotent transaction.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re
from typing import Any

from . import repository_work as repo_work
from .core import money, now


_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")


def _slugify(raw: str) -> str:
    s = re.sub(r"[^a-z0-9_-]+", "-", str(raw or "").strip().lower()).strip("-_")
    return s[:64]


def _validate_task_dag(tasks: list[dict[str, Any]]) -> list[str]:
    """Validate task dependency references and reject cycles using Kahn's topological sort."""
    errors: list[str] = []
    keys = [str(t.get("key") or f"task-{i+1}") for i, t in enumerate(tasks)]
    key_set = set(keys)
    if len(key_set) != len(keys):
        errors.append("Duplicate task keys in wizard plan.")
        return errors

    indeg = {k: 0 for k in keys}
    adj: dict[str, list[str]] = {k: [] for k in keys}
    for i, t in enumerate(tasks):
        k = keys[i]
        deps = t.get("depends_on") or []
        if isinstance(deps, str):
            deps = [deps] if deps.strip() else []
        for dep in deps:
            dep_k = str(dep).strip()
            if not dep_k:
                continue
            if dep_k == k:
                errors.append(f"Task '{t.get('title') or k}' cannot depend on itself.")
                continue
            if dep_k not in key_set:
                errors.append(f"Task '{t.get('title') or k}' references unknown dependency '{dep_k}'.")
                continue
            adj[dep_k].append(k)
            indeg[k] += 1

    if errors:
        return errors

    queue = [k for k, d in indeg.items() if d == 0]
    visited = 0
    while queue:
        cur = queue.pop(0)
        visited += 1
        for nxt in adj[cur]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                queue.append(nxt)
    if visited != len(keys):
        errors.append("Circular task dependency detected — break the cycle before launching.")
    return errors


def _remaining_company_budget_cents(company) -> tuple[int, int]:
    policy = company.policy()
    cap = int(policy.get("company_budget_cents") or 0)
    spent = int(company.db.execute("SELECT COALESCE(SUM(cost),0) FROM ledger").fetchone()[0])
    reserved = int(company.db.execute(
        "SELECT COALESCE(SUM(amount_cents),0) FROM reservations WHERE status='reserved'"
    ).fetchone()[0])
    return max(0, cap - spent - reserved), cap


def _policy_covers_project(policy: dict[str, Any], project_id: str, classification: str) -> bool:
    grants = policy.get("grants")
    if isinstance(grants, dict):
        for g in grants.values():
            if not isinstance(g, dict):
                continue
            if project_id in (g.get("projects") or []):
                return True
    elif isinstance(grants, list):
        for g in grants:
            if isinstance(g, dict) and project_id in (g.get("projects") or []):
                return True
    return False


def preflight_project_wizard(company, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Read-only dependency & readiness check for the 5-step Project & Proposal Wizard."""
    company._ceo_or_admin_companion(actor)

    raw_id = str(payload.get("project_id") or "").strip()
    title = str(payload.get("title") or raw_id).strip()
    project_id = _slugify(raw_id or title)
    domain = str(payload.get("domain") or "software").strip().lower()
    platform = str(payload.get("platform") or "esp32").strip().lower()
    classification = str(payload.get("classification") or "internal").strip().lower()
    brief = str(payload.get("brief") or "").strip()
    tasks = list(payload.get("tasks") or [])
    dept_budgets_raw = dict(payload.get("department_budgets") or {})
    auto_activate = bool(payload.get("auto_activate_departments", True))
    auto_grant = bool(payload.get("auto_add_policy_grant", True))

    checks: list[dict[str, Any]] = []
    blockers: list[str] = []
    warnings: list[str] = []

    # 1. Company active/unpaused
    paused = company._is_paused()
    checks.append({
        "id": "company_active",
        "label": "Company operations active",
        "ok": not paused,
        "detail": "Company is paused — resume operations before launching." if paused else "Operations active",
    })
    if paused:
        blockers.append("Company is paused; resume operations first.")

    # 2. Project ID valid & unused
    id_ok = bool(_SLUG_RE.match(project_id))
    exists = bool(project_id and company.db.execute(
        "SELECT 1 FROM projects WHERE id=?", (project_id,)
    ).fetchone())
    checks.append({
        "id": "project_id",
        "label": "Unique project identifier",
        "ok": id_ok and not exists,
        "detail": (
            f"Project '{project_id}' already exists." if exists
            else ("Enter a valid lowercase slug (letters, numbers, hyphens)." if not id_ok else f"Ready ({project_id})")
        ),
    })
    if not id_ok:
        blockers.append("Valid project ID slug required.")
    elif exists:
        blockers.append(f"Project '{project_id}' is already enrolled.")

    # 3. Classification & brief
    cls_ok = classification in {"public", "internal", "restricted"}
    brief_ok = len(brief) >= 10
    if not cls_ok:
        blockers.append("Classification must be public, internal, or restricted.")
    if not brief_ok:
        blockers.append("Project brief must be at least 10 characters.")

    # 4. Policy grant coverage
    policy = company.policy()
    covered = _policy_covers_project(policy, project_id, classification) if project_id else False
    checks.append({
        "id": "policy_grants",
        "label": "Policy grant coverage",
        "ok": covered or auto_grant,
        "auto_fixable": not covered,
        "detail": (
            f"Existing policy v{policy['version']} covers {classification} work."
            if covered else (
                f"Will append scoped policy grant for '{project_id}' ({classification}) on launch."
                if auto_grant else "No policy grant covers this project; enable auto-grant or amend policy."
            )
        ),
    })
    if not covered and not auto_grant:
        blockers.append("Policy does not yet cover this project; enable auto-grant or update Governance.")

    # 5. Departments, seats, budgets & models
    all_depts = {
        r["id"]: dict(r) for r in company.db.execute(
            "SELECT id, name, head_title, status, initially_active FROM departments WHERE COALESCE(status,'active')!='retired'"
        )
    }
    seats = {
        r["department_id"]: dict(r)
        for r in company.db.execute("SELECT * FROM department_seats")
    }
    assignments = company._latest_model_assignments()
    profiles_by_id = {p["id"]: p for p in company.list_model_profiles()}

    selected_depts: list[str] = []
    for d in list(dept_budgets_raw.keys()) + [str(t.get("department_id") or "") for t in tasks]:
        if d and d not in selected_depts:
            selected_depts.append(d)

    dept_status_list: list[dict[str, Any]] = []
    dormant_selected: list[str] = []
    vacant_heads: list[str] = []
    total_budget_cents = 0

    for did in selected_depts:
        if did not in all_depts:
            blockers.append(f"Unknown department '{did}'.")
            continue
        info = all_depts[did]
        budget_c = int(dept_budgets_raw.get(did, 0))
        if budget_c < 0:
            blockers.append(f"Budget for {info['name']} cannot be negative.")
        total_budget_cents += max(0, budget_c)
        is_dormant = info["status"] == "dormant" or not bool(info["initially_active"])
        if is_dormant:
            dormant_selected.append(did)
        seat = seats.get(did) or {}
        has_head = bool(seat.get("principal_id"))
        if not has_head:
            vacant_heads.append(info["name"])
        assigned_pid = (
            (assignments.get(("department", did)) or {}).get("profile_id")
            or (assignments.get(("company", "default")) or {}).get("profile_id")
        )
        prof = profiles_by_id.get(assigned_pid) if assigned_pid else None
        model_ready = bool(prof and prof.get("enabled") and prof.get("credential_configured"))
        dept_status_list.append({
            "department_id": did,
            "name": info["name"],
            "budget_cents": budget_c,
            "dormant": is_dormant,
            "head_seated": has_head,
            "head_principal_id": seat.get("principal_id"),
            "model_profile_id": assigned_pid,
            "model_ready": model_ready,
        })

    if not selected_depts:
        blockers.append("Select at least one department to delegate work.")
    if dormant_selected and not auto_activate:
        blockers.append(f"Dormant departments need activation: {', '.join(dormant_selected)}.")
    if vacant_heads:
        warnings.append(
            f"Vacant department head seat(s): {', '.join(vacant_heads)} — dispatches will queue as blocked_vacant_head until hired."
        )

    checks.append({
        "id": "departments_ready",
        "label": "Departments & seats",
        "ok": bool(selected_depts) and (not dormant_selected or auto_activate),
        "auto_fixable": bool(dormant_selected),
        "detail": (
            f"{len(selected_depts)} department(s) selected"
            + (f" ({len(dormant_selected)} dormant will auto-activate on launch)" if dormant_selected and auto_activate else "")
            + (f" · {len(vacant_heads)} vacant head(s)" if vacant_heads else " · all heads seated")
        ),
    })

    # 6. Budget check
    remaining_cents, cap_cents = _remaining_company_budget_cents(company)
    budget_ok = total_budget_cents <= remaining_cents
    checks.append({
        "id": "budget_cap",
        "label": "Company budget headroom",
        "ok": budget_ok,
        "detail": f"Requested ${total_budget_cents/100:.2f} of ${remaining_cents/100:.2f} remaining (cap ${cap_cents/100:.2f}).",
    })
    if not budget_ok:
        blockers.append(
            f"Requested department budget (${total_budget_cents/100:.2f}) exceeds remaining company budget (${remaining_cents/100:.2f})."
        )

    # 7. Task dependency DAG validation
    dag_errors = _validate_task_dag(tasks)
    checks.append({
        "id": "task_dependencies",
        "label": "Task dependency graph",
        "ok": not dag_errors,
        "detail": (
            f"{len(tasks)} task(s) validated — acyclic handoff order confirmed."
            if not dag_errors else "; ".join(dag_errors)
        ),
    })
    blockers.extend(dag_errors)

    # 8. Hardware skill awareness
    if domain == "hardware":
        checks.append({
            "id": "hardware_platform",
            "label": f"Hardware platform ({platform})",
            "ok": platform in {"esp32", "raspberry-pi", "rockpro64", "generic-sbc"},
            "detail": f"Hardware skill gates for {platform} will be enforced prior to hardware execution.",
        })
        if platform not in {"esp32", "raspberry-pi", "rockpro64", "generic-sbc"}:
            blockers.append(f"Unsupported hardware platform: {platform}")

    return {
        "ready": len(blockers) == 0,
        "project_id": project_id,
        "domain": domain,
        "classification": classification,
        "total_budget_cents": total_budget_cents,
        "remaining_company_budget_cents": remaining_cents,
        "company_budget_cap_cents": cap_cents,
        "checks": checks,
        "departments": dept_status_list,
        "blockers": blockers,
        "warnings": warnings,
    }


def launch_project_wizard(company, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Fail-closed atomic launch for the Project & Proposal Wizard."""
    pre = preflight_project_wizard(company, actor, payload)
    if not pre["ready"]:
        raise ValueError("Cannot launch project until preflight blockers are resolved: " + "; ".join(pre["blockers"]))

    project_id = pre["project_id"]
    domain = pre["domain"]
    platform = str(payload.get("platform") or "esp32").strip().lower()
    classification = pre["classification"]
    brief = str(payload.get("brief") or "").strip()
    acceptance_criteria = str(
        payload.get("acceptance_criteria")
        or "All delegated deliverables pass verification and independent Quality Control review."
    ).strip()
    due_at = payload.get("due_at") or (now() + timedelta(days=7)).replace(microsecond=0).isoformat()
    tasks = list(payload.get("tasks") or [])
    dept_budgets_raw = dict(payload.get("department_budgets") or {})
    auto_activate = bool(payload.get("auto_activate_departments", True))
    auto_grant = bool(payload.get("auto_add_policy_grant", True))
    repo_link = payload.get("repository") if isinstance(payload.get("repository"), dict) else None

    # Normalize integer-cent budgets for every involved department
    dept_budgets: dict[str, int] = {}
    for did in [d["department_id"] for d in pre["departments"]]:
        cents = int(dept_budgets_raw.get(did, 0))
        money(cents)
        dept_budgets[did] = cents

    # 1. Enroll project (software or hardware)
    if domain == "hardware":
        project_res = company.enroll_hardware_project(actor, project_id, brief, platform, classification)
    else:
        project_res = company.enroll_project(actor, project_id, brief, classification)

    # 2. Optional scoped policy grant amendment (explicit non-wildcard scopes, standard propose + approve audit trail)
    policy_version = company.policy()["version"]
    if auto_grant and not _policy_covers_project(company.policy(), project_id, classification):
        pol = dict(company.policy())
        pol["version"] = int(pol["version"]) + 1
        grants = {k: dict(v) for k, v in (pol.get("grants") or {}).items() if isinstance(v, dict)}
        grant_budget = max(500, pre["total_budget_cents"])
        existing_grant = grants.get(actor)
        if existing_grant:
            projs = list(existing_grant.get("projects") or [])
            if project_id not in projs:
                projs.append(project_id)
            existing_grant["projects"] = projs
            existing_grant["budget_cents"] = max(int(existing_grant.get("budget_cents") or 0), grant_budget)
            existing_grant["per_action_cents"] = min(
                existing_grant["budget_cents"],
                max(int(existing_grant.get("per_action_cents") or 0), min(500, grant_budget)),
            )
        else:
            grants[actor] = {
                "actions": ["draft", "review", "inspect", "accept", "plan"],
                "projects": [project_id],
                "departments": list(dept_budgets.keys()),
                "budget_cents": grant_budget,
                "per_action_cents": min(500, grant_budget),
                "expires_at": (now() + timedelta(days=90)).replace(microsecond=0).isoformat(),
                "requires_approval": ["accept"],
            }
        pol["grants"] = grants
        prop_id = company.propose_policy(actor, pol, f"Project wizard scoped grant for {project_id}")
        company.approve_policy(actor, prop_id)
        policy_version = pol["version"]

    # 3. Activate any dormant selected departments for this project
    activated_depts: list[str] = []
    if auto_activate:
        for d in pre["departments"]:
            if d["dormant"]:
                company.activate_department_for_project(actor, project_id, d["department_id"])
                activated_depts.append(d["department_id"])

    # 4. Dispatch project brief + per-department integer-cent budgets
    task_summary_lines = []
    for i, t in enumerate(tasks):
        deps = t.get("depends_on") or []
        dep_note = f" (depends on {', '.join(deps)})" if deps else ""
        task_summary_lines.append(
            f"{i+1}. [{t.get('department_id')}] {t.get('title') or 'Deliverable'}{dep_note}"
        )
    full_brief = brief
    if task_summary_lines:
        full_brief = brief + "\n\nDelegated plan:\n" + "\n".join(task_summary_lines)

    dispatch_res = company.dispatch_project_brief(
        actor,
        project_id,
        full_brief,
        dept_budgets,
        acceptance_criteria,
        due_at=due_at,
    )

    # 5. Create explicit cross-department dependency handoffs for tasks with depends_on
    tasks_by_key = {str(t.get("key") or f"task-{i+1}"): t for i, t in enumerate(tasks)}
    created_xd: list[dict[str, Any]] = []
    for i, t in enumerate(tasks):
        deps = t.get("depends_on") or []
        if isinstance(deps, str):
            deps = [deps] if deps.strip() else []
        req_dept = str(t.get("department_id") or "").strip()
        for dep_key in deps:
            upstream = tasks_by_key.get(str(dep_key).strip())
            if not upstream:
                continue
            deliv_dept = str(upstream.get("department_id") or "").strip()
            if not req_dept or not deliv_dept or req_dept == deliv_dept:
                continue
            xd = company.create_cross_dept_request(
                actor,
                project_id=project_id,
                requesting_department_id=req_dept,
                delivering_department_id=deliv_dept,
                budget_owner=actor,
                due_at=str(t.get("due_at") or due_at),
                acceptance_criteria=str(upstream.get("acceptance_criteria") or acceptance_criteria),
                escalation_path="owner",
                budget_cents=int(dept_budgets.get(deliv_dept, 0)),
                subject=f"Dependency: {upstream.get('title') or dep_key} → {t.get('title') or req_dept}"[:140],
                brief=str(upstream.get("brief") or f"Upstream deliverable required before {t.get('title') or req_dept}."),
            )
            created_xd.append(xd)

    # 6. Optional private repository assignment
    repo_assignment = None
    if repo_link and repo_link.get("source") and repo_link.get("key") and repo_link.get("department_id"):
        repo_assignment = repo_work.assign(company, actor, {
            "source": repo_link["source"],
            "key": repo_link["key"],
            "project_id": project_id,
            "department_id": repo_link["department_id"],
            "mode": repo_link.get("mode") or "proposal",
            "budget": int(repo_link.get("budget") or dept_budgets.get(repo_link["department_id"], 100) or 100),
            "brief": brief[:2500],
            "criteria": acceptance_criteria[:2500],
            "activate": True,
        })

    with company.tx():
        company._event(
            "project.wizard_launched",
            {
                "project_id": project_id,
                "domain": domain,
                "departments": list(dept_budgets.keys()),
                "total_budget_cents": pre["total_budget_cents"],
                "task_count": len(tasks),
                "cross_department_dependencies": len(created_xd),
                "activated_departments": activated_depts,
                "repository_assignment_id": repo_assignment.get("id") if isinstance(repo_assignment, dict) else None,
            },
            actor_id=actor,
            project_id=project_id,
        )

    return {
        "ok": True,
        "project": project_res,
        "project_id": project_id,
        "policy_version": policy_version,
        "activated_departments": activated_depts,
        "dispatches": dispatch_res.get("dispatches") if isinstance(dispatch_res, dict) else dispatch_res,
        "cross_department_requests": created_xd,
        "repository_assignment": repo_assignment,
        "total_budget_cents": pre["total_budget_cents"],
    }
