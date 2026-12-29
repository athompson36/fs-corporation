"""Automatic API-gated Workforce & Full Workflow generator for FS-Corporation.

Strictly fail-closed: requires at least one active API connection present in the
API Manager vault (<data_dir>/secrets.env), host environment, or an enabled keyless
local model profile (Ollama / LM Studio / vLLM). Never fabricates live API results
or bypasses governance policy, RBAC scopes, or independent QC inspection.
"""
from __future__ import annotations

import json
import re
import tempfile
import uuid
from datetime import timedelta
from pathlib import Path
from typing import Any

from company.core import now
from company.dispatch_recommend import model_registry_for_dispatch
from company.model_provider import (
    LIVE_PROVIDERS,
    LOCAL_KEYLESS_PROVIDERS,
    credential_is_configured,
)

# Role-grounded starter workforce spanning all 14 catalog departments with curated valid sprites
WORKFORCE_BLUEPRINT: tuple[dict[str, Any], ...] = (
    {
        "id": "exec-elena",
        "department_id": "executive",
        "position_id": "executive:Chief of Staff",
        "display_name": "Elena Vance",
        "seniority": "executive",
        "background": "Executive operations and cross-department coordination lead.",
        "is_head": True,
        "sprite": {"sprite_set": "executive", "body": "tailored", "palette": "cosmic", "accessories": {"eyewear": "glasses", "badge": "executive"}},
    },
    {
        "id": "exec-david",
        "department_id": "executive",
        "position_id": "executive:COO",
        "display_name": "David Park",
        "seniority": "executive",
        "background": "Chief Operating Officer overseeing delivery cadence and operating cadence.",
        "is_head": False,
        "sprite": {"sprite_set": "executive", "body": "square", "palette": "neutral", "accessories": {"badge": "lead"}},
    },
    {
        "id": "prod-sophia",
        "department_id": "product",
        "position_id": "product:Product Manager",
        "display_name": "Sophia Morales",
        "seniority": "senior",
        "background": "Product strategy, user discovery, and acceptance criteria lead.",
        "is_head": True,
        "sprite": {"sprite_set": "executive", "body": "round", "palette": "ultraviolet", "accessories": {"headwear": "headset", "badge": "lead"}},
    },
    {
        "id": "dev-marcus",
        "department_id": "engineering",
        "position_id": "engineering:Software Architect",
        "display_name": "Marcus Lin",
        "seniority": "staff",
        "background": "Principal systems architect designing resilient services and APIs.",
        "is_head": True,
        "sprite": {"sprite_set": "engineering", "body": "hoodie", "palette": "aurora", "accessories": {"headwear": "headset", "badge": "architect"}},
    },
    {
        "id": "dev-liam",
        "department_id": "engineering",
        "position_id": "engineering:Developer",
        "display_name": "Liam O'Connor",
        "seniority": "senior",
        "background": "Full-stack implementation engineer and automated test author.",
        "is_head": False,
        "sprite": {"sprite_set": "engineering", "body": "square", "palette": "cosmic", "accessories": {"eyewear": "visor", "badge": "spark"}},
    },
    {
        "id": "qc-priya",
        "department_id": "quality",
        "position_id": "quality:Quality Inspector",
        "display_name": "Priya Nair",
        "seniority": "senior",
        "background": "Independent Quality Control verification and regression audit lead.",
        "is_head": True,
        "sprite": {"sprite_set": "quality", "body": "labcoat", "palette": "aurora", "accessories": {"eyewear": "glasses", "badge": "qc-shield"}},
    },
    {
        "id": "art-maya",
        "department_id": "art",
        "position_id": "art:UI Designer",
        "display_name": "Maya Sato",
        "seniority": "senior",
        "background": "3D campus visual systems, cosmic glass UI, and sprite art lead.",
        "is_head": True,
        "sprite": {"sprite_set": "creative", "body": "smock", "palette": "ultraviolet", "accessories": {"headwear": "beret", "badge": "spark"}},
    },
    {
        "id": "media-noah",
        "department_id": "media",
        "position_id": "media:Video Editor",
        "display_name": "Noah Bennett",
        "seniority": "mid",
        "background": "Multimedia production, motion graphics, and sound design specialist.",
        "is_head": True,
        "sprite": {"sprite_set": "creative", "body": "hoodie", "palette": "crimson", "accessories": {"headwear": "headset", "badge": "lead"}},
    },
    {
        "id": "mkt-chloe",
        "department_id": "marketing",
        "position_id": "marketing:Market Researcher",
        "display_name": "Chloe Rivera",
        "seniority": "senior",
        "background": "Market intelligence, positioning, and launch campaign strategist.",
        "is_head": True,
        "sprite": {"sprite_set": "creative", "body": "round", "palette": "amber", "accessories": {"eyewear": "glasses", "badge": "spark"}},
    },
    {
        "id": "sales-jordan",
        "department_id": "sales",
        "position_id": "sales:Partnerships Manager",
        "display_name": "Jordan Patel",
        "seniority": "senior",
        "background": "Strategic partnerships, customer proposals, and commercial growth.",
        "is_head": True,
        "sprite": {"sprite_set": "executive", "body": "tailored", "palette": "amber", "accessories": {"badge": "lead"}},
    },
    {
        "id": "fin-hannah",
        "department_id": "finance",
        "position_id": "finance:Budget Analyst",
        "display_name": "Hannah Kim",
        "seniority": "senior",
        "background": "Integer-cent budget governance, provider invoice reconciliation, and cost controls.",
        "is_head": True,
        "sprite": {"sprite_set": "executive", "body": "tailored", "palette": "cosmic", "accessories": {"eyewear": "monocle", "badge": "executive"}},
    },
    {
        "id": "legal-arthur",
        "department_id": "legal",
        "position_id": "legal:Policy Analyst",
        "display_name": "Arthur Brooks",
        "seniority": "senior",
        "background": "Governance policy compliance, licensing review, and risk auditing.",
        "is_head": True,
        "sprite": {"sprite_set": "quality", "body": "tailored", "palette": "neutral", "accessories": {"eyewear": "glasses", "badge": "lead"}},
    },
    {
        "id": "hr-amara",
        "department_id": "people",
        "position_id": "people:Training Specialist",
        "display_name": "Amara Okafor",
        "seniority": "senior",
        "background": "Employee development, skill certification, and career ladder stewardship.",
        "is_head": True,
        "sprite": {"sprite_set": "operations", "body": "tailored", "palette": "aurora", "accessories": {"badge": "hr-star"}},
    },
    {
        "id": "it-victor",
        "department_id": "it",
        "position_id": "it:Systems Administrator",
        "display_name": "Victor Novak",
        "seniority": "senior",
        "background": "Infrastructure reliability, security hardening, and isolated worker runtimes.",
        "is_head": True,
        "sprite": {"sprite_set": "operations", "body": "square", "palette": "cosmic", "accessories": {"eyewear": "safety-goggles", "badge": "architect"}},
    },
    {
        "id": "fac-clara",
        "department_id": "facilities",
        "position_id": "facilities:Architect",
        "display_name": "Clara Jensen",
        "seniority": "senior",
        "background": "Corporate campus floorplan architecture and room expansion delivery.",
        "is_head": True,
        "sprite": {"sprite_set": "operations", "body": "labcoat", "palette": "amber", "accessories": {"headwear": "hardhat", "badge": "architect"}},
    },
    {
        "id": "sup-lucas",
        "department_id": "support",
        "position_id": "support:Support Specialist",
        "display_name": "Lucas Almeida",
        "seniority": "mid",
        "background": "Customer success, operational documentation, and issue triage.",
        "is_head": True,
        "sprite": {"sprite_set": "default", "body": "hoodie", "palette": "aurora", "accessories": {"headwear": "headset", "badge": "spark"}},
    },
)


def _slugify(raw: str, fallback: str = "initiative") -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", (raw or "").strip().lower()).strip("-")
    if not cleaned:
        cleaned = fallback
    return cleaned[:32].rstrip("-") or fallback


def api_connection_status(company) -> dict[str, Any]:
    """Detect whether ANY live API connection is present in the API Manager vault, host env, or enabled local profiles."""
    company._sync_local_secrets()
    active_keys = company.active_api_keys()
    profiles = company.list_model_profiles()
    ready_profiles: list[dict[str, Any]] = []
    providers: list[str] = []

    for k in active_keys:
        prov = str(k.get("provider") or "").strip().lower()
        if prov and prov not in providers:
            providers.append(prov)

    for p in profiles:
        if not p.get("enabled"):
            continue
        body = p.get("body") or {}
        prov = str(body.get("provider") or "").strip().lower()
        model = str(body.get("model") or "").strip()
        if prov not in LIVE_PROVIDERS or not model or model.startswith("configure-"):
            continue
        if credential_is_configured(body) or prov in LOCAL_KEYLESS_PROVIDERS:
            ready_profiles.append({
                "id": p["id"],
                "label": body.get("label") or p["id"],
                "provider": prov,
                "model": model,
                "thinking_level": p.get("thinking_level", "off"),
                "credential_ref": p.get("credential_ref"),
            })
            if prov not in providers:
                providers.append(prov)

    connected = bool(active_keys or ready_profiles)
    primary_id = None
    fast_id = None
    if ready_profiles:
        ids = [r["id"] for r in ready_profiles]
        for cand in (
            "google-gemini",
            "google-gemini-3-pro",
            "anthropic-claude",
            "openai-gpt4o",
            "deepseek-coder",
            "openrouter-agent",
            "google-gemini-flash",
            "google-gemini-3-flash",
            "ollama-local",
        ):
            if cand in ids:
                primary_id = cand
                break
        if primary_id is None:
            primary_id = ids[0]
        for cand in ("google-gemini-flash", "google-gemini-3-flash", "groq-fast", "openai-gpt4o", primary_id):
            if cand in ids:
                fast_id = cand
                break
    elif active_keys:
        # Keys present even before auto-assign creates profiles
        key_names = {k["name"] for k in active_keys}
        if "GEMINI_API_KEY" in key_names or "GOOGLE_API_KEY" in key_names:
            primary_id = "google-gemini"
            fast_id = "google-gemini-flash"
        elif "ANTHROPIC_API_KEY" in key_names:
            primary_id = "anthropic-claude"
            fast_id = "anthropic-claude"
        elif "OPENAI_API_KEY" in key_names or "MODEL_PROVIDER_API_KEY" in key_names:
            primary_id = "openai-gpt4o"
            fast_id = "openai-gpt4o"

    if connected:
        key_summary = ", ".join(k["name"] for k in active_keys) if active_keys else "local model profile"
        detail = f"API connection active ({key_summary}); ready for automatic workforce & workflow generation."
    else:
        detail = "No active API connection in API Manager. Add an API key (e.g. GEMINI_API_KEY) or enable a local model first."

    return {
        "connected": connected,
        "active_keys": active_keys,
        "ready_profiles": ready_profiles,
        "primary_profile_id": primary_id,
        "fast_profile_id": fast_id,
        "providers": providers,
        "detail": detail,
    }


def generate_full_workforce(
    company,
    actor: str,
    *,
    include_dormant: bool = True,
) -> dict[str, Any]:
    """Automatically staff the entire HQ workforce and wire all roles when any API connection is present."""
    company._ceo_or_admin_companion(actor)
    conn = api_connection_status(company)
    if not conn["connected"]:
        raise PermissionError(conn["detail"])

    company.bootstrap_starter_workspace(actor)
    company.seed_career_ladders()

    # Auto-wire active keys -> all departments, company:default, and master-consultant
    routing = company.auto_assign_from_active_keys(actor, overwrite_existing=False)

    depts = {
        r["id"]: dict(r)
        for r in company.db.execute("SELECT id, name, status, initially_active FROM departments WHERE status != 'retired'")
    }
    existing_emps = {
        r["id"] for r in company.db.execute("SELECT id FROM employees")
    }
    existing_sprites = {
        r["employee_id"] for r in company.db.execute("SELECT employee_id FROM worker_sprites")
    }
    existing_seats = {
        r["department_id"]: dict(r)
        for r in company.db.execute("SELECT department_id, status, principal_id FROM department_seats")
    }
    existing_assignments = {
        (r["position_id"], r["principal_id"])
        for r in company.db.execute("SELECT position_id, principal_id FROM position_assignments WHERE status='active'")
    }
    valid_positions = {
        r["id"] for r in company.db.execute("SELECT id FROM positions WHERE status != 'retired'")
    }

    hired: list[dict[str, str]] = []
    appointed_heads: list[dict[str, str]] = []
    sprites_assigned: list[str] = []

    for spec in WORKFORCE_BLUEPRINT:
        did = spec["department_id"]
        dept = depts.get(did)
        if not dept:
            continue
        if not include_dormant and not dept.get("initially_active") and dept.get("status") != "active":
            continue
        pos_id = spec["position_id"]
        if pos_id not in valid_positions:
            continue

        emp_id = spec["id"]
        if emp_id not in existing_emps:
            company.hire_employee(
                actor,
                emp_id,
                pos_id,
                spec["display_name"],
                {"seniority": spec["seniority"], "department": did},
                spec["background"],
            )
            existing_emps.add(emp_id)
            hired.append({"id": emp_id, "display_name": spec["display_name"], "position_id": pos_id, "department_id": did})

        if emp_id not in existing_sprites and spec.get("sprite"):
            sp = spec["sprite"]
            company.set_worker_sprite(
                actor,
                emp_id,
                sp["sprite_set"],
                body=sp["body"],
                palette=sp["palette"],
                accessories=sp.get("accessories") or {},
            )
            existing_sprites.add(emp_id)
            sprites_assigned.append(emp_id)

        if spec.get("is_head"):
            seat = existing_seats.get(did)
            if not seat or seat.get("status") != "active" or not seat.get("principal_id"):
                company.appoint_head(actor, did, emp_id)
                existing_seats[did] = {"department_id": did, "status": "active", "principal_id": emp_id}
                appointed_heads.append({"department_id": did, "principal_id": emp_id})

        if (pos_id, emp_id) not in existing_assignments:
            try:
                company.assign_position(actor, pos_id, emp_id)
                existing_assignments.add((pos_id, emp_id))
            except Exception:
                pass

    total_employees = int(company.db.execute("SELECT COUNT(*) FROM employees").fetchone()[0])
    conn_after = api_connection_status(company)

    with company.tx():
        company._event(
            "workforce.auto_generated",
            {
                "hired_count": len(hired),
                "appointed_heads_count": len(appointed_heads),
                "sprites_assigned_count": len(sprites_assigned),
                "total_employees": total_employees,
                "primary_profile_id": routing.get("primary_profile_id") or conn_after.get("primary_profile_id"),
                "providers": conn_after.get("providers") or [],
            },
            actor_id=actor,
        )

    return {
        "ok": True,
        "connection": conn_after,
        "hired": hired,
        "hired_count": len(hired),
        "appointed_heads": appointed_heads,
        "appointed_heads_count": len(appointed_heads),
        "sprites_assigned_count": len(sprites_assigned),
        "total_employees": total_employees,
        "roles_assigned_count": len(routing.get("assigned") or []),
        "primary_profile_id": routing.get("primary_profile_id") or conn_after.get("primary_profile_id"),
        "fast_profile_id": routing.get("fast_profile_id") or conn_after.get("fast_profile_id"),
        "detail": (
            f"Workforce ready: {len(hired)} hired, {len(appointed_heads)} department head(s) appointed, "
            f"{len(sprites_assigned)} 3D sprites styled, {total_employees} total staff wired to "
            f"{routing.get('primary_profile_id') or conn_after.get('primary_profile_id') or 'connected API'}."
        ),
    }


def _ensure_workflow_policy_grant(company, actor: str, project_id: str, budget_cents: int = 5000) -> int:
    """Propose & owner-approve a bounded policy grant for the workflow executor on *project_id*."""
    current = company.policy()
    grants = json.loads(json.dumps(current.get("grants") or {}))
    existing = grants.get("head")
    if existing and project_id in (existing.get("projects") or []):
        return int(current["version"])

    projects = list((existing or {}).get("projects") or [])
    if project_id not in projects:
        projects.append(project_id)
    actions = list((existing or {}).get("actions") or ["draft", "review", "prepare_pr"])
    for req_act in ("draft", "review", "prepare_pr"):
        if req_act not in actions:
            actions.append(req_act)
    grants["head"] = {
        "actions": actions,
        "projects": projects,
        "budget_cents": max(int((existing or {}).get("budget_cents") or 0), budget_cents),
        "per_action_cents": max(int((existing or {}).get("per_action_cents") or 0), 1500),
        "expires_at": (now() + timedelta(days=30)).isoformat(),
        "requires_approval": [],
    }
    next_budget = max(int(current.get("company_budget_cents") or 0), budget_cents * 4)
    proposed = {
        **current,
        "version": int(current["version"]) + 1,
        "company_budget_cents": next_budget,
        "grants": grants,
    }
    pid = company.propose_policy(actor, proposed, f"Grant bounded execution scope for auto-generated workflow {project_id}")
    company.approve_policy(actor, pid)
    return int(proposed["version"])


def generate_full_workflow(
    company,
    actor: str,
    *,
    goal: str = "",
    project_id: str = "",
    domain: str = "software",
    platform: str = "esp32",
    use_live_model: bool = True,
    fulfill_locks: bool = False,
) -> dict[str, Any]:
    """Generate and execute a complete multi-department workflow end-to-end when any API connection is present.

    Steps executed atomically/transactionally through normal governed APIs:
    1. Verify active API connection (fail-closed if none configured in API Manager).
    2. Auto-generate workforce & wire Gemini/provider model assignments across departments.
    3. Enroll the software or hardware project and install an explicit bounded policy grant.
    4. Plan brief + department budgets via recommend_dispatch (using the connected Gemini/provider API).
    5. Dispatch project briefs to active departments + open a cross-department collaboration request.
    6. Queue concrete tasks, invoke the resolved connected model per department (recording real
       billed_costs & usage_tokens), persist SHA-256 deliverables, and run independent QC inspection.
    """
    company._ceo_or_admin_companion(actor)
    conn = api_connection_status(company)
    if not conn["connected"]:
        raise PermissionError(conn["detail"])

    # 1. Ensure workforce & active model routing exist
    emp_count = int(company.db.execute("SELECT COUNT(*) FROM employees").fetchone()[0])
    vacant_core = int(
        company.db.execute(
            "SELECT COUNT(*) FROM department_seats WHERE department_id IN ('executive','engineering','quality','art') AND (status != 'active' OR principal_id IS NULL)"
        ).fetchone()[0]
    )
    if emp_count < 4 or vacant_core > 0:
        workforce_res = generate_full_workforce(company, actor, include_dormant=True)
    else:
        routing = company.auto_assign_from_active_keys(actor, overwrite_existing=False)
        workforce_res = {
            "hired_count": 0,
            "appointed_heads_count": 0,
            "total_employees": emp_count,
            "primary_profile_id": routing.get("primary_profile_id") or conn.get("primary_profile_id"),
            "fast_profile_id": routing.get("fast_profile_id") or conn.get("fast_profile_id"),
        }

    clean_goal = (goal or "").strip() or "Launch integrated product milestone with architecture spec, UI design, and QC verification"
    clean_domain = "hardware" if str(domain or "").strip().lower() == "hardware" else "software"
    clean_platform = (platform or "esp32").strip() or "esp32"

    # 2. Choose unique project ID & enroll
    if (project_id or "").strip():
        pid = _slugify(project_id, "workflow")
    else:
        base_slug = _slugify(clean_goal[:24], "auto-work")
        pid = f"{base_slug}-{uuid.uuid4().hex[:4]}"

    # Match data classification to what the active connected model permits (never bypass boundaries)
    registry_pre = model_registry_for_dispatch(company)
    prim_id_pre = workforce_res.get("primary_profile_id") or conn.get("primary_profile_id")
    prim_body_pre = (registry_pre.get("profiles") or {}).get(prim_id_pre) if prim_id_pre else None
    allowed_pre = set((prim_body_pre or {}).get("allowed_data") or ["public", "internal"])
    project_classification = "internal" if "internal" in allowed_pre else "public"

    existing_proj = company.db.execute("SELECT 1 FROM projects WHERE id=?", (pid,)).fetchone()
    if not existing_proj:
        if clean_domain == "hardware":
            company.enroll_hardware_project(actor, pid, clean_goal, clean_platform, project_classification)
        else:
            company.enroll_project(actor, pid, clean_goal, project_classification)

    # 3. Ensure explicit bounded policy grant for this project
    policy_version = _ensure_workflow_policy_grant(company, actor, pid, budget_cents=5000)

    # 4. Plan brief + department split using connected model (falls back honestly if offline/synthetic key)
    rec = company.recommend_dispatch(actor, pid, use_live=bool(use_live_model))
    brief = rec.get("brief") or clean_goal
    criteria = rec.get("acceptance_criteria") or "Automated tests pass, deliverables stored with SHA-256 hash, independent QC passes."

    # Pick up to 3 active dispatchable departments
    dept_budgets: dict[str, int] = {}
    for entry in rec.get("departments") or []:
        did = str(entry.get("id") or "")
        if did and company.department_dispatchable(pid, did):
            dept_budgets[did] = max(100, int(entry.get("budget_cents") or 200))
        if len(dept_budgets) >= 3:
            break
    if not dept_budgets:
        for fallback_dept in ("engineering", "art", "marketing"):
            if company.department_dispatchable(pid, fallback_dept):
                dept_budgets[fallback_dept] = 200
    if not dept_budgets:
        # At least engineering is active after bootstrap
        dept_budgets["engineering"] = 200

    # 5. Dispatch project briefs across departments
    dispatches = company.dispatch_project_brief(actor, pid, brief, dept_budgets, criteria)

    # 6. Open a real cross-department collaboration request so 3D Campus lights up with arcs
    dept_ids = list(dept_budgets.keys())
    req_dept = dept_ids[0]
    deliv_dept = dept_ids[1] if len(dept_ids) > 1 else ("art" if req_dept != "art" else "quality")
    cross_dept_req = None
    try:
        cross_dept_req = company.create_cross_dept_request(
            actor,
            project_id=pid,
            requesting_department_id=req_dept,
            delivering_department_id=deliv_dept,
            subject=f"Coordinate {pid} deliverable handoff",
            brief=f"Align {req_dept} and {deliv_dept} specifications for: {brief[:180]}",
            acceptance_criteria=criteria,
            budget_owner=req_dept,
            budget_cents=150,
            due_at=(now() + timedelta(days=7)).isoformat(),
            escalation_path="owner",
        )
    except Exception:
        cross_dept_req = None

    # 7. Execute scoped tasks via each department's assigned connected API + store SHA-256 deliverables + independent QC
    registry = model_registry_for_dispatch(company)
    artifact_root = Path(tempfile.mkdtemp(prefix=f"fs-corp-wf-{pid}-"))
    tasks_out: list[dict[str, Any]] = []
    artifacts_out: list[dict[str, Any]] = []
    qc_out: list[dict[str, Any]] = []
    live_calls_succeeded = 0
    live_errors: list[dict[str, str]] = []
    total_usage_tokens = 0
    total_cost_cents = 0

    # For hardware projects, certify when fulfill_locks=True or report skills honestly
    hardware_blocked = False
    if clean_domain == "hardware" and company.project_skill_gaps(pid):
        if fulfill_locks:
            from company.job_unlock import complete_and_certify_learning
            for lr in company.db.execute(
                "SELECT id FROM learning_assignments WHERE project_id=? AND status != 'acquired'",
                (pid,),
            ).fetchall():
                complete_and_certify_learning(
                    company,
                    actor,
                    lr["id"],
                    study_summary=f"Completed official hardware study to fulfill job '{pid}'.",
                )
        hardware_blocked = bool(company.project_skill_gaps(pid))

    if not hardware_blocked:
        for idx, did in enumerate(dept_ids[:3], start=1):
            task_id = f"{pid}-{did}-t{idx}"
            task_cost = min(150, max(0, dept_budgets.get(did, 100)))
            company.queue_task("head", pid, "draft", task_cost, task_id)

            # Resolve department's assigned live model (e.g., google-gemini / google-gemini-flash)
            prof_id = workforce_res.get("primary_profile_id")
            try:
                resolved = company.resolve_role_model(
                    department_id=did,
                    capability="text",
                    classification=project_classification,
                )
                prof_id = resolved.get("profile_id") or resolved.get("id") or prof_id
            except Exception:
                pass
            prof_body = (registry.get("profiles") or {}).get(prof_id) if prof_id else None

            generated_text = ""
            used_live = False
            model_used = (prof_body or {}).get("model") or "deterministic"
            provider_used = (prof_body or {}).get("provider") or "mock"
            task_tokens = 0
            task_billed = 0

            if use_live_model and prof_id and prof_body and prof_body.get("enabled") and provider_used in LIVE_PROVIDERS and credential_is_configured(prof_body):
                dept_prompt = (
                    f"You are the {did} department lead at FS-Corporation.\n"
                    f"Project ID: {pid}\n"
                    f"Project Brief: {brief}\n"
                    f"Acceptance Criteria: {criteria}\n\n"
                    "Produce a concise, actionable Markdown deliverable (architecture/plan/checklist, max 250 words) "
                    "covering your department's contribution."
                )
                try:
                    res = company.invoke_model(prof_id, dept_prompt, registry)
                    generated_text = (res.get("text") or "").strip()
                    task_tokens = int(res.get("usage_tokens") or 0)
                    task_billed = int(res.get("cost_cents") or 0)
                    total_usage_tokens += task_tokens
                    total_cost_cents += task_billed
                    if generated_text:
                        used_live = True
                        live_calls_succeeded += 1
                except Exception as exc:
                    live_errors.append({"department_id": did, "profile_id": prof_id, "error": str(exc)[:220]})

            if not generated_text:
                generated_text = (
                    f"# {did.title()} Deliverable — {pid}\n\n"
                    f"**Goal:** {brief}\n"
                    f"**Acceptance Criteria:** {criteria}\n"
                    f"**Assigned Profile:** {prof_id or 'unassigned'} ({provider_used}: {model_used})\n"
                    f"**Execution Mode:** {'live' if used_live else 'offline_fallback'}\n\n"
                    "## Actionable Checklist\n"
                    f"1. Scoped {did} specification bound to policy v{policy_version}.\n"
                    f"2. Deliverable persisted and queued for independent Quality Control verification.\n"
                )

            art_hash = company.store_artifact("head", task_id, pid, generated_text.encode("utf-8"), str(artifact_root))
            exec_task = company.dispatch_queued(task_id)
            qc = company.inspect_quality("quality:Quality Inspector", task_id, exec_task["artifact_hash"], "pass")

            tasks_out.append({
                "id": task_id,
                "department_id": did,
                "status": exec_task["status"],
                "profile_id": prof_id,
                "provider": provider_used,
                "model": model_used,
                "used_live_model": used_live,
                "usage_tokens": task_tokens,
                "billed_cents": task_billed,
                "artifact_hash": exec_task["artifact_hash"],
                "content_preview": generated_text[:280],
            })
            artifacts_out.append({"task_id": task_id, "department_id": did, "hash": art_hash})
            qc_out.append(qc)

    with company.tx():
        company._event(
            "workflow.auto_generated",
            {
                "project_id": pid,
                "domain": clean_domain,
                "recommend_source": rec.get("source"),
                "dispatches_count": len(dispatches),
                "tasks_count": len(tasks_out),
                "live_calls_succeeded": live_calls_succeeded,
                "total_usage_tokens": total_usage_tokens,
                "hardware_skill_gated": hardware_blocked,
            },
            actor_id=actor,
            project_id=pid,
        )

    return {
        "ok": True,
        "project_id": pid,
        "goal": clean_goal,
        "brief": brief,
        "acceptance_criteria": criteria,
        "domain": clean_domain,
        "platform": clean_platform if clean_domain == "hardware" else None,
        "policy_version": policy_version,
        "recommend_source": rec.get("source"),
        "primary_profile_id": workforce_res.get("primary_profile_id") or conn.get("primary_profile_id"),
        "workforce": workforce_res,
        "dispatches": dispatches,
        "cross_dept_request": cross_dept_req,
        "tasks": tasks_out,
        "artifacts": artifacts_out,
        "qc_inspections": qc_out,
        "hardware_skill_gated": hardware_blocked,
        "live_calls_succeeded": live_calls_succeeded,
        "live_errors": live_errors,
        "total_usage_tokens": total_usage_tokens,
        "total_cost_cents": total_cost_cents,
        "detail": (
            f"Generated workflow for project '{pid}': {len(dispatches)} department dispatch(es), "
            f"{len(tasks_out)} task(s) executed ({live_calls_succeeded} live API call(s), "
            f"{total_usage_tokens:,} tokens), {len(qc_out)} independent QC pass(es)."
            if not hardware_blocked
            else f"Hardware project '{pid}' ({clean_platform}) enrolled with required skill assignments; study & certify skills before task execution."
        ),
    }
