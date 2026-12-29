"""AI Recruiting Office & Direct 3D Employee Interaction engine for FS-Corporation.

Strictly fail-closed: AI candidate generation and live employee interactions
require an active AI agent API connection (API Manager 0600 vault, host env,
or enabled local keyless model) and honor per-connection USD dollar spend limits
and token budgets enforced in Company.invoke_model().

Employee interactions are strictly advisory/conversational task data — they
never alter company policy or bypass CEO approvals.
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Any

import httpx

from company.auto_bootstrap import api_connection_status
from company.core import canonical, now
from company.dispatch_recommend import model_registry_for_dispatch
from company.model_provider import (
    LIVE_PROVIDERS,
    LOCAL_KEYLESS_PROVIDERS,
    credential_is_configured,
    list_provider_models,
)


_NON_CHAT_MODEL_TOKENS = (
    "tts", "transcribe", "whisper", "embedding", "embed", "imagen", "image",
    "veo", "audio", "realtime", "moderation", "dall-e", "babbage", "davinci",
    "aqa", "bisect", "robotics", "computer-use", "customtools",
)


def _discover_fallback_model_id(body: dict[str, Any], *, exclude: set[str] | None = None) -> str | None:
    """When a configured model id returns 404, query the provider /models catalog for a live text model."""
    provider = str(body.get("provider") or "").lower()
    if provider not in ("gemini", "anthropic", "openai", "openai-compatible"):
        return None
    skip = {m.strip().lower() for m in (exclude or set()) if m}
    cur = str(body.get("model") or "").strip().lower()
    if cur:
        skip.add(cur)
    try:
        cat = list_provider_models(
            provider,
            base_url=body.get("base_url"),
            credential_ref=body.get("credential_ref"),
            headers=body.get("headers"),
        )
    except Exception:
        return None
    if not cat.get("ok"):
        return None
    models = [
        m for m in (cat.get("models") or [])
        if isinstance(m, str)
        and m.strip()
        and m.strip().lower() not in skip
        and not any(bad in m.lower() for bad in _NON_CHAT_MODEL_TOKENS)
    ]
    if not models:
        return None
    if provider == "gemini":
        concrete = [m for m in models if "gemini-" in m.lower() and not m.lower().endswith("-latest")]
        stable = [m for m in concrete if "preview" not in m.lower() and "-exp" not in m.lower()]
        flash_pool = [m for m in (stable or concrete) if "flash" in m.lower() and "lite" not in m.lower()]
        pool = flash_pool or stable or concrete or models
        pool.sort(key=lambda s: ("preview" not in s.lower(), "flash" in s.lower(), s), reverse=True)
        return pool[0]
    if provider == "anthropic":
        preferred = [m for m in models if "claude-sonnet" in m.lower() or "claude-opus" in m.lower()]
        pool = preferred or models
        pool.sort(key=lambda s: ("sonnet" in s.lower(), s), reverse=True)
        return pool[0]
    preferred = [m for m in models if any(k in m.lower() for k in ("gpt-4o", "gpt-5", "gpt-4.1"))]
    pool = preferred or models
    pool.sort(reverse=True)
    return pool[0]


class ProviderGenerationError(RuntimeError):
    """Raised when every active AI provider fails (quota/429, network, or malformed reply)."""

    def __init__(self, message: str, *, status_code: int = 502, attempts: list[dict[str, Any]] | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.attempts = attempts or []


def _extract_json_block(text: str) -> Any:
    """Robustly extract a JSON object or array from an LLM response."""
    raw = str(text or "").strip()
    if not raw:
        raise ValueError("Model returned an empty response")
    # 1) Direct parse
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    # 2) Fenced ```json ... ``` block
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw, re.IGNORECASE)
    if fence:
        try:
            return json.loads(fence.group(1).strip())
        except json.JSONDecodeError:
            pass
    # 3) Outer { ... } or [ ... ]
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start = raw.find(open_ch)
        end = raw.rfind(close_ch)
        if start != -1 and end > start:
            try:
                return json.loads(raw[start : end + 1])
            except json.JSONDecodeError:
                pass
    raise ValueError("AI model response did not contain valid JSON candidate data")


def _model_quality_rank(profile: dict[str, Any]) -> tuple[int, int, int, str]:
    """Higher tuple sorts first: prefer current stable production models over preview tiers."""
    body = profile.get("body") or {}
    provider = str(body.get("provider") or "").lower()
    model = str(body.get("model") or "").lower()
    is_stable = 0 if any(tok in model for tok in ("preview", "-exp", "experimental")) else 1
    tier = 40
    if any(k in model for k in ("gemini-4", "gemini-3.8", "gemini-3.7", "gemini-3.6", "gemini-3.5", "claude-opus", "claude-sonnet-5", "claude-sonnet-4", "gpt-5", "o3", "gpt-4.1")):
        tier = 105
    elif any(k in model for k in ("gemini-2.5-pro", "gemini-3")):
        tier = 95
    elif any(k in model for k in ("gemini-2.5-flash", "claude-3-7", "claude-3-5", "gpt-4o", "deepseek-reasoner", "grok-3")):
        tier = 85
    elif any(k in model for k in ("gemini", "claude", "gpt-4", "llama-3.3", "qwen", "mistral-large")):
        tier = 70
    elif provider in LOCAL_KEYLESS_PROVIDERS:
        tier = 50
    provider_bonus = 20 if provider in {"anthropic", "gemini", "openai"} else (10 if provider in LIVE_PROVIDERS else 0)
    return (is_stable, tier, provider_bonus, str(profile.get("id") or ""))


def select_ranked_active_models(
    company, preferred_profile_id: str | None = None
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return (ranked_ready_profiles, dispatch_registry) or raise PermissionError if unavailable."""
    conn = api_connection_status(company)
    if not conn.get("connected"):
        raise PermissionError(
            "An active AI agent API connection is required. Add an API key in API Manager or enable a local model first."
        )

    usage = company.token_usage_summary(limit=1)
    by_pid = {row["profile_id"]: row for row in usage.get("by_profile", [])}
    profiles = company.list_model_profiles()
    ready = []
    exhausted_reasons = []

    for prof in profiles:
        body = prof.get("body") or {}
        provider = str(body.get("provider") or "").lower()
        if not prof.get("enabled") or provider == "mock" or provider not in LIVE_PROVIDERS:
            continue
        if provider not in LOCAL_KEYLESS_PROVIDERS and not credential_is_configured(body):
            continue
        stats = by_pid.get(prof["id"], {})
        if stats.get("spend_limit_exceeded"):
            exhausted_reasons.append(
                f"{prof['id']} (${stats.get('cost_cents', 0)/100:.2f} / ${stats.get('spend_limit_cents', 0)/100:.2f})"
            )
            continue
        if stats.get("budget_exhausted"):
            exhausted_reasons.append(f"{prof['id']} (token budget exhausted)")
            continue
        ready.append(prof)

    if not ready:
        if exhausted_reasons:
            raise PermissionError(
                "All connected AI agent API profiles have reached their usage limit: "
                + ", ".join(exhausted_reasons)
            )
        # If an API key exists in vault/env but starter profiles weren't auto-wired yet,
        # wire them cleanly so the CEO never hits a dead-end.
        company.auto_assign_from_active_keys(company.ceo, overwrite_existing=False)
        profiles = company.list_model_profiles()
        for prof in profiles:
            body = prof.get("body") or {}
            provider = str(body.get("provider") or "").lower()
            if prof.get("enabled") and provider in LIVE_PROVIDERS and (
                provider in LOCAL_KEYLESS_PROVIDERS or credential_is_configured(body)
            ):
                ready.append(prof)

    if not ready:
        raise PermissionError(
            "No enabled AI model profile with configured credentials is available."
        )

    ready.sort(key=_model_quality_rank, reverse=True)
    if preferred_profile_id:
        preferred = [p for p in ready if p["id"] == preferred_profile_id]
        others = [p for p in ready if p["id"] != preferred_profile_id]
        if preferred:
            ready = preferred + others

    return ready, model_registry_for_dispatch(company)


def select_best_active_model(company, preferred_profile_id: str | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return (best_profile_summary, dispatch_registry) or raise PermissionError if unavailable."""
    ranked, registry = select_ranked_active_models(company, preferred_profile_id=preferred_profile_id)
    return ranked[0], registry


def list_openings(company) -> dict[str, Any]:
    """List all non-retired departments, vacant head seats (minimum operating seats), vacant positions, and filled positions."""
    depts = [
        dict(r)
        for r in company.db.execute(
            """SELECT id, name, head_title, mission, room_type, status, initially_active
               FROM departments
               WHERE status != 'retired'
               ORDER BY display_order, name, id"""
        )
    ]
    dept_map = {d["id"]: d for d in depts}

    seats = {}
    for row in company.db.execute(
        "SELECT department_id, principal_id, title, status FROM department_seats"
    ):
        seats[row["department_id"]] = dict(row)

    active_assignments: dict[str, list[str]] = {}
    for row in company.db.execute(
        "SELECT position_id, principal_id FROM position_assignments WHERE status='active'"
    ):
        active_assignments.setdefault(row["position_id"], []).append(row["principal_id"])

    emp_by_pos: dict[str, list[dict[str, Any]]] = {}
    for row in company.db.execute(
        "SELECT id, position_id, display_name FROM employees WHERE status='active'"
    ):
        emp_by_pos.setdefault(row["position_id"], []).append(dict(row))

    positions = [
        dict(r)
        for r in company.db.execute(
            """SELECT id, department_id, title, status
               FROM positions
               WHERE status='active'
               ORDER BY department_id, display_order, title, id"""
        )
    ]

    openings: list[dict[str, Any]] = []
    minimum_operating_openings: list[dict[str, Any]] = []
    all_positions: list[dict[str, Any]] = []
    seen_pos = set()

    for d in depts:
        did = d["id"]
        seat = seats.get(did)
        head_title = (seat.get("title") if seat else None) or d.get("head_title") or "Department Head"
        head_pos_id = f"{did}:{head_title}"
        head_filled = bool(seat and seat.get("status") in {"active", "filled"} and seat.get("principal_id"))
        if not head_filled:
            head_entry = {
                "opening_id": f"head:{did}",
                "department_id": did,
                "department_name": d["name"],
                "department_status": d["status"],
                "position_id": head_pos_id,
                "title": head_title,
                "purpose": d.get("mission") or f"Lead {d['name']}",
                "is_head": True,
                "vacant": True,
                "incumbent_count": len(emp_by_pos.get(head_pos_id, [])),
            }
            openings.append(head_entry)
            minimum_operating_openings.append(head_entry)

    for pos in positions:
        pid = pos["id"]
        did = pos["department_id"]
        if did not in dept_map:
            continue
        seen_pos.add(pid)
        incumbents = emp_by_pos.get(pid, [])
        assigned = active_assignments.get(pid, [])
        occupied = bool(incumbents or assigned)
        seat = seats.get(did)
        is_head_role = bool(
            (seat and seat.get("title") == pos["title"])
            or dept_map[did].get("head_title") == pos["title"]
        )
        entry = {
            "opening_id": pid,
            "department_id": did,
            "department_name": dept_map[did]["name"],
            "position_id": pid,
            "title": pos["title"],
            "purpose": pos.get("purpose") or dept_map[did].get("mission") or "",
            "is_head": is_head_role,
            "vacant": not occupied,
            "incumbent_count": len(incumbents),
        }
        all_positions.append(entry)
        if not occupied and not any(o["position_id"] == pid for o in openings):
            openings.append(entry)

    # Also include department head slots in all_positions if not yet in positions table
    for d in depts:
        did = d["id"]
        seat = seats.get(did)
        head_title = (seat.get("title") if seat else None) or d.get("head_title") or "Department Head"
        head_pos_id = f"{did}:{head_title}"
        head_filled = bool(seat and seat.get("status") in {"active", "filled"} and seat.get("principal_id"))
        if head_pos_id not in seen_pos:
            incumbents = emp_by_pos.get(head_pos_id, [])
            all_positions.append({
                "opening_id": head_pos_id,
                "department_id": did,
                "department_name": d["name"],
                "position_id": head_pos_id,
                "title": head_title,
                "purpose": d.get("mission") or "",
                "is_head": True,
                "vacant": not head_filled and len(incumbents) == 0,
                "incumbent_count": len(incumbents) or (1 if head_filled else 0),
            })

    operating_departments = len(depts) - len(minimum_operating_openings)
    vacant_by_department: dict[str, int] = {}
    for op in openings:
        did = str(op.get("department_id") or "")
        if did:
            vacant_by_department[did] = vacant_by_department.get(did, 0) + 1
    vacant_non_head_count = sum(1 for op in openings if not op.get("is_head"))
    return {
        "vacant_openings": openings,
        "minimum_operating_openings": minimum_operating_openings,
        "minimum_operating_vacant_count": len(minimum_operating_openings),
        "vacant_non_head_count": vacant_non_head_count,
        "vacant_by_department": vacant_by_department,
        "total_departments": len(depts),
        "operating_departments": operating_departments,
        "all_positions": all_positions,
        "departments": depts,
        "vacant_count": len(openings),
    }


def _normalize_sprite(company, raw_sprite: dict[str, Any] | None, department_id: str | None = None) -> dict[str, Any]:
    """Validate and normalize a candidate sprite strictly against config/sprite-sets.json."""
    sets = company.list_sprite_sets().get("sprite_sets", [])
    by_id = {s["id"]: s for s in sets}
    if not by_id:
        return {"sprite_set": "default", "body": "round", "palette": "cosmic", "accessories": {}}

    dept_default_set = {
        "executive": "executive",
        "finance": "executive",
        "sales": "executive",
        "engineering": "engineering",
        "product": "executive",
        "quality": "quality",
        "legal": "quality",
        "security": "quality",
        "art": "creative",
        "media": "creative",
        "marketing": "creative",
        "operations": "operations",
        "people": "operations",
        "support": "operations",
    }.get(str(department_id or "").lower(), "default")

    src = raw_sprite if isinstance(raw_sprite, dict) else {}
    set_id = str(src.get("sprite_set") or "").strip()
    if set_id not in by_id:
        set_id = dept_default_set if dept_default_set in by_id else next(iter(by_id))
    spec = by_id[set_id]
    bodies = spec.get("body") or spec.get("bodies") or ["round"]
    palettes = spec.get("allowed_palettes") or spec.get("palettes") or ["cosmic"]
    body = str(src.get("body") or "").strip()
    if body not in bodies:
        body = bodies[0]
    palette = str(src.get("palette") or "").strip()
    if palette not in palettes:
        palette = palettes[0]

    acc_catalog = spec.get("layers") or spec.get("accessories") or {}
    raw_acc = src.get("accessories") if isinstance(src.get("accessories"), dict) else {}
    clean_acc: dict[str, str] = {}
    for slot, allowed_vals in acc_catalog.items():
        val = str(raw_acc.get(slot) or "").strip()
        if val and val in allowed_vals:
            clean_acc[slot] = val

    return {
        "sprite_set": set_id,
        "body": body,
        "palette": palette,
        "accessories": clean_acc,
    }


def _clean_str_list(value: Any, *, max_items: int = 10, max_len: int = 60) -> list[str]:
    if isinstance(value, str):
        parts = [p.strip() for p in re.split(r"[,;\n]+", value) if p.strip()]
    elif isinstance(value, list):
        parts = [str(p).strip() for p in value if str(p).strip()]
    else:
        parts = []
    out: list[str] = []
    seen = set()
    for item in parts:
        clean = item[:max_len]
        key = clean.lower()
        if clean and key not in seen:
            seen.add(key)
            out.append(clean)
        if len(out) >= max_items:
            break
    return out


def _serialize_candidate(row) -> dict[str, Any]:
    d = dict(row)
    d["assign_as_head"] = bool(d.get("assign_as_head"))
    try:
        d["personality_traits"] = json.loads(d.pop("personality_json", "[]") or "[]")
    except Exception:
        d["personality_traits"] = []
    try:
        d["skills"] = json.loads(d.pop("skills_json", "[]") or "[]")
    except Exception:
        d["skills"] = []
    try:
        d["sprite"] = json.loads(d.pop("sprite_json", "{}") or "{}")
    except Exception:
        d["sprite"] = {}
    return d


def list_candidates(company, status: str | None = None) -> dict[str, Any]:
    if status:
        rows = company.db.execute(
            "SELECT * FROM recruiting_candidates WHERE status=? ORDER BY created_at DESC, id",
            (status,),
        ).fetchall()
    else:
        rows = company.db.execute(
            "SELECT * FROM recruiting_candidates ORDER BY CASE status WHEN 'draft' THEN 0 WHEN 'hired' THEN 1 ELSE 2 END, created_at DESC, id"
        ).fetchall()
    return {"candidates": [_serialize_candidate(r) for r in rows]}


def generate_candidates(
    company,
    actor: str,
    *,
    count: int = 3,
    department_id: str | None = None,
    position_id: str | None = None,
    focus_notes: str = "",
    profile_id: str | None = None,
) -> dict[str, Any]:
    """Use the best available active AI model to generate tailored recruiting candidates."""
    company._hr_or_ceo(actor)
    n = int(count)
    if n < 1 or n > 5:
        raise ValueError("count must be between 1 and 5")

    ranked_profiles, registry = select_ranked_active_models(company, preferred_profile_id=profile_id)
    best_profile = ranked_profiles[0]
    best_pid = best_profile["id"]
    best_body = best_profile.get("body") or {}

    opening_info = list_openings(company)
    vacant = opening_info["vacant_openings"]
    all_positions = opening_info["all_positions"]
    departments = opening_info["departments"]
    valid_dept_ids = {d["id"] for d in departments}

    target_slots: list[dict[str, Any]] = []
    if position_id:
        for p in all_positions:
            if p["position_id"] == position_id:
                target_slots.append(p)
                break
        if not target_slots and ":" in position_id:
            did, title = position_id.split(":", 1)
            if did in valid_dept_ids:
                target_slots.append({
                    "department_id": did,
                    "position_id": position_id,
                    "title": title,
                    "purpose": focus_notes or f"{title} in {did}",
                    "is_head": False,
                })
    elif department_id:
        if department_id not in valid_dept_ids:
            raise ValueError(f"Unknown department: {department_id}")
        target_slots = [o for o in vacant if o["department_id"] == department_id]
        if not target_slots:
            target_slots = [p for p in all_positions if p["department_id"] == department_id]
    else:
        target_slots = vacant[: max(n, 6)] or all_positions[: max(n, 6)]

    if not target_slots:
        raise ValueError("No active departments or job openings available for recruiting")

    existing_names = [
        r["display_name"]
        for r in company.db.execute("SELECT display_name FROM employees WHERE status='active'")
    ] + [
        r["display_name"]
        for r in company.db.execute("SELECT display_name FROM recruiting_candidates WHERE status='draft'")
    ]
    sprite_sets = company.list_sprite_sets().get("sprite_sets", [])
    sprite_summary = [
        {
            "id": s["id"],
            "bodies": s.get("body") or s.get("bodies") or [],
            "palettes": s.get("allowed_palettes") or s.get("palettes") or [],
            "accessories": s.get("layers") or s.get("accessories") or {},
        }
        for s in sprite_sets
    ]

    slot_descriptions = [
        {
            "department_id": s["department_id"],
            "position_id": s["position_id"],
            "title": s["title"],
            "is_head": bool(s.get("is_head")),
            "purpose": s.get("purpose", ""),
        }
        for s in target_slots[:8]
    ]

    prompt = (
        "You are the Executive Recruiting Director for FS-Corporation.\n"
        f"Generate exactly {n} distinct, realistic, high-craft job candidate profiles tailored to these open roles.\n"
        "Respond ONLY with a valid JSON object matching this exact schema (no markdown fences, no commentary):\n"
        '{"candidates": [{"display_name": "Full Name", "target_department_id": "dept_id", '
        '"target_position_id": "dept_id:Title", "assign_as_head": false, '
        '"headline": "Concise 1-line specialty", "background": "2-sentence career experience", '
        '"viewpoint": "1-sentence work philosophy", "growth_focus": "Next skill/leadership milestone", '
        '"communication_style": "e.g. Direct & analytical", "work_style": "e.g. Deep-focus builder", '
        '"personality_traits": ["Trait 1", "Trait 2", "Trait 3", "Trait 4"], '
        '"skills": ["Skill 1", "Skill 2", "Skill 3", "Skill 4", "Skill 5"], '
        '"sprite": {"sprite_set": "valid_set_id", "body": "valid_body", "palette": "valid_palette", '
        '"accessories": {"headwear": "...", "eyewear": "...", "badge": "..."}}}]}\n\n'
        f"Target openings: {json.dumps(slot_descriptions)}\n"
        f"Valid sprite catalog (choose ONLY exact values from here): {json.dumps(sprite_summary)}\n"
        f"Avoid repeating these existing names: {json.dumps(existing_names[:40])}\n"
        + (f"CEO Recruiting Focus Notes: {focus_notes.strip()[:400]}\n" if focus_notes and focus_notes.strip() else "")
    )

    # Try active models in ranked order so a 429/quota or transient error on one provider
    # automatically fails over to the next healthy configured AI connection.
    llm_result = None
    raw_items = None
    attempts: list[dict[str, Any]] = []
    for candidate_prof in ranked_profiles:
        try_pid = candidate_prof["id"]
        try_body = candidate_prof.get("body") or {}
        try_provider = str(try_body.get("provider") or "").lower()
        overrides: dict[str, Any] = {
            "max_tokens": max(int(try_body.get("max_tokens") or 0), 4096),
            # Structured JSON candidate profiles do not need heavy reasoning budgets that can truncate JSON
            "thinking_level": "off",
        }
        if try_provider == "gemini":
            overrides["response_mime_type"] = "application/json"
        reg_copy = {
            "profiles": {
                k: (dict(v, **overrides) if k == try_pid else v)
                for k, v in registry.get("profiles", {}).items()
            }
        }
        try:
            res = company.invoke_model(try_pid, prompt, reg_copy)
            parsed = _extract_json_block(res.get("text") or "")
            items = parsed.get("candidates") if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else None)
            if not isinstance(items, list) or not items:
                raise ValueError("AI model returned zero candidate profiles")
            best_profile = candidate_prof
            best_pid = try_pid
            best_body = try_body
            llm_result = res
            raw_items = items
            break
        except PermissionError:
            # Spend/token cap on this profile: continue if another profile is available
            attempts.append({"profile_id": try_pid, "status": 403, "error": "usage limit reached"})
            continue
        except LookupError as exc:
            # Model ID retired/404 on provider: try a live-discovered model on same provider before moving on
            attempts.append({"profile_id": try_pid, "status": 404, "error": str(exc)[:220]})
            alt_model = _discover_fallback_model_id(try_body)
            if alt_model and alt_model != try_body.get("model"):
                alt_overrides = dict(overrides, model=alt_model)
                alt_reg = {
                    "profiles": {
                        k: (dict(v, **alt_overrides) if k == try_pid else v)
                        for k, v in registry.get("profiles", {}).items()
                    }
                }
                try:
                    res = company.invoke_model(try_pid, prompt, alt_reg)
                    parsed = _extract_json_block(res.get("text") or "")
                    items = parsed.get("candidates") if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else None)
                    if isinstance(items, list) and items:
                        best_profile = candidate_prof
                        best_pid = try_pid
                        best_body = dict(try_body, model=alt_model)
                        llm_result = res
                        raw_items = items
                        break
                except Exception as alt_exc:
                    attempts.append({"profile_id": f"{try_pid}({alt_model})", "status": 502, "error": str(alt_exc)[:220]})
            continue
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code if exc.response is not None else 502
            attempts.append({"profile_id": try_pid, "status": code, "error": str(exc)[:220]})
            continue
        except (httpx.HTTPError, ValueError, RuntimeError, TimeoutError, OSError, NotImplementedError) as exc:
            attempts.append({"profile_id": try_pid, "status": 502, "error": str(exc)[:220]})
            continue

    if llm_result is None or raw_items is None:
        all_403 = bool(attempts) and all(a.get("status") == 403 for a in attempts)
        if all_403:
            raise PermissionError("All connected AI agent API profiles have reached their usage limit.")
        all_429 = bool(attempts) and all(a.get("status") == 429 for a in attempts)
        summary = "; ".join(f"{a['profile_id']} ({a['error']})" for a in attempts[:4])
        raise ProviderGenerationError(
            f"All active AI model connections failed to generate candidates: {summary}",
            status_code=429 if all_429 else 502,
            attempts=attempts,
        )

    created: list[dict[str, Any]] = []
    seen_names = {nm.lower() for nm in existing_names}
    stamp = now().isoformat()

    with company.tx():
        for idx, raw_cand in enumerate(raw_items[:n]):
            if not isinstance(raw_cand, dict):
                continue
            slot = target_slots[idx % len(target_slots)]
            cand_dept = str(raw_cand.get("target_department_id") or "").strip()
            if cand_dept not in valid_dept_ids:
                cand_dept = slot["department_id"]
            cand_pos = str(raw_cand.get("target_position_id") or "").strip()
            if not cand_pos or ":" not in cand_pos or not cand_pos.startswith(f"{cand_dept}:"):
                cand_pos = slot["position_id"]
            assign_head = bool(raw_cand.get("assign_as_head", slot.get("is_head", False)))

            display_name = str(raw_cand.get("display_name") or "").strip()[:80]
            if not display_name:
                display_name = f"Candidate {idx + 1}"
            if display_name.lower() in seen_names:
                display_name = f"{display_name} ({idx + 1})"
            seen_names.add(display_name.lower())

            headline = str(raw_cand.get("headline") or f"Candidate for {cand_pos.split(':', 1)[1]}").strip()[:160]
            background = str(
                raw_cand.get("background")
                or raw_cand.get("bio")
                or f"Experienced specialist applying for {cand_pos.split(':', 1)[1]} in {cand_dept}."
            ).strip()[:600]
            viewpoint = str(raw_cand.get("viewpoint") or "Ship verifiable, high-craft outcomes.").strip()[:240]
            growth_focus = str(raw_cand.get("growth_focus") or "Cross-department leadership").strip()[:160]
            comm_style = str(raw_cand.get("communication_style") or "Clear and structured").strip()[:120]
            work_style = str(raw_cand.get("work_style") or "Methodical and collaborative").strip()[:120]
            traits = _clean_str_list(raw_cand.get("personality_traits"), max_items=8, max_len=50)
            if not traits:
                traits = ["Analytical", "Collaborative", "Detail-oriented", "Proactive"]
            skills = _clean_str_list(raw_cand.get("skills"), max_items=12, max_len=60)
            if not skills:
                skills = [cand_pos.split(":", 1)[1], f"{cand_dept.title()} Strategy"]
            sprite = _normalize_sprite(company, raw_cand.get("sprite"), cand_dept)

            cid = f"cand-{uuid.uuid4().hex[:12]}"
            company.db.execute(
                """INSERT INTO recruiting_candidates(
                     id, created_at, updated_at, created_by, status,
                     display_name, target_department_id, target_position_id, assign_as_head,
                     headline, background, viewpoint, growth_focus,
                     communication_style, work_style,
                     personality_json, skills_json, sprite_json,
                     generated_by_profile_id, generated_by_model, hired_employee_id)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    cid, stamp, stamp, actor, "draft",
                    display_name, cand_dept, cand_pos, 1 if assign_head else 0,
                    headline, background, viewpoint, growth_focus,
                    comm_style, work_style,
                    canonical(traits), canonical(skills), canonical(sprite),
                    best_pid, str(best_body.get("model") or best_pid), None,
                ),
            )
            row = company.db.execute("SELECT * FROM recruiting_candidates WHERE id=?", (cid,)).fetchone()
            created.append(_serialize_candidate(row))

        company._event(
            "recruiting.candidates_generated",
            {
                "count": len(created),
                "profile_id": best_pid,
                "model": best_body.get("model"),
                "candidate_ids": [c["id"] for c in created],
                "cost_cents": int(llm_result.get("cost_cents") or 0),
                "usage_tokens": int(llm_result.get("usage_tokens") or 0),
            },
            actor_id=actor,
        )

    return {
        "candidates": created,
        "openings": opening_info,
        "profile_id": best_pid,
        "provider": best_body.get("provider"),
        "model_used": best_body.get("model"),
        "cost_cents": int(llm_result.get("cost_cents") or 0),
        "usage_tokens": int(llm_result.get("usage_tokens") or 0),
        "failover_attempts": attempts,
    }


def update_candidate(company, actor: str, candidate_id: str, patch: dict[str, Any]) -> dict[str, Any]:
    """Customize a generated recruiting candidate's name, traits, skills, sprite, and target opening."""
    company._hr_or_ceo(actor)
    row = company.db.execute("SELECT * FROM recruiting_candidates WHERE id=?", (candidate_id,)).fetchone()
    if not row:
        raise LookupError("Recruiting candidate not found")
    if row["status"] != "draft":
        raise ValueError(f"Candidate {candidate_id} is already {row['status']} and cannot be edited")

    cur = _serialize_candidate(row)
    display_name = str(patch.get("display_name", cur["display_name"]) or "").strip()[:80]
    if not display_name:
        raise ValueError("Candidate display_name is required")

    target_dept = str(patch.get("target_department_id", cur["target_department_id"]) or "").strip()
    if target_dept:
        if not company.db.execute("SELECT 1 FROM departments WHERE id=?", (target_dept,)).fetchone():
            raise ValueError(f"Unknown department: {target_dept}")
    target_pos = str(patch.get("target_position_id", cur["target_position_id"]) or "").strip()
    if target_pos and ":" not in target_pos and target_dept:
        target_pos = f"{target_dept}:{target_pos}"
    if target_pos and ":" in target_pos and not target_dept:
        target_dept = target_pos.split(":", 1)[0]

    assign_as_head = bool(patch.get("assign_as_head", cur["assign_as_head"]))
    headline = str(patch.get("headline", cur["headline"]) or "").strip()[:160]
    background = str(patch.get("background", cur["background"]) or "").strip()[:600]
    viewpoint = str(patch.get("viewpoint", cur["viewpoint"]) or "").strip()[:240]
    growth_focus = str(patch.get("growth_focus", cur["growth_focus"]) or "").strip()[:160]
    comm_style = str(patch.get("communication_style", cur["communication_style"]) or "").strip()[:120]
    work_style = str(patch.get("work_style", cur["work_style"]) or "").strip()[:120]
    traits = (
        _clean_str_list(patch["personality_traits"], max_items=10, max_len=50)
        if "personality_traits" in patch
        else cur["personality_traits"]
    )
    skills = (
        _clean_str_list(patch["skills"], max_items=16, max_len=60)
        if "skills" in patch
        else cur["skills"]
    )
    sprite = (
        _normalize_sprite(company, patch["sprite"], target_dept)
        if "sprite" in patch
        else _normalize_sprite(company, cur["sprite"], target_dept)
    )

    with company.tx():
        company.db.execute(
            """UPDATE recruiting_candidates
               SET updated_at=?, display_name=?, target_department_id=?, target_position_id=?,
                   assign_as_head=?, headline=?, background=?, viewpoint=?, growth_focus=?,
                   communication_style=?, work_style=?, personality_json=?, skills_json=?, sprite_json=?
               WHERE id=?""",
            (
                now().isoformat(), display_name, target_dept, target_pos,
                1 if assign_as_head else 0, headline, background, viewpoint, growth_focus,
                comm_style, work_style, canonical(traits), canonical(skills), canonical(sprite),
                candidate_id,
            ),
        )
        company._event(
            "recruiting.candidate_updated",
            {"candidate_id": candidate_id, "display_name": display_name},
            actor_id=actor,
        )
    updated = company.db.execute("SELECT * FROM recruiting_candidates WHERE id=?", (candidate_id,)).fetchone()
    return _serialize_candidate(updated)


def dismiss_candidate(company, actor: str, candidate_id: str) -> dict[str, Any]:
    company._hr_or_ceo(actor)
    row = company.db.execute("SELECT * FROM recruiting_candidates WHERE id=?", (candidate_id,)).fetchone()
    if not row:
        raise LookupError("Recruiting candidate not found")
    with company.tx():
        company.db.execute(
            "UPDATE recruiting_candidates SET status='dismissed', updated_at=? WHERE id=?",
            (now().isoformat(), candidate_id),
        )
        company._event("recruiting.candidate_dismissed", {"candidate_id": candidate_id}, actor_id=actor)
    updated = company.db.execute("SELECT * FROM recruiting_candidates WHERE id=?", (candidate_id,)).fetchone()
    return _serialize_candidate(updated)


def hire_candidate(
    company,
    actor: str,
    candidate_id: str,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Hire a customized recruiting candidate into any chosen job opening and place them in HQ."""
    company._hr_or_ceo(actor)
    if overrides:
        cand = update_candidate(company, actor, candidate_id, overrides)
    else:
        row = company.db.execute("SELECT * FROM recruiting_candidates WHERE id=?", (candidate_id,)).fetchone()
        if not row:
            raise LookupError("Recruiting candidate not found")
        if row["status"] != "draft":
            raise ValueError(f"Candidate {candidate_id} is already {row['status']}")
        cand = _serialize_candidate(row)

    dept_id = str(cand.get("target_department_id") or "").strip()
    pos_id = str(cand.get("target_position_id") or "").strip()
    if not pos_id and dept_id:
        dept_row = company.db.execute("SELECT head_title FROM departments WHERE id=?", (dept_id,)).fetchone()
        title = (dept_row["head_title"] if dept_row and dept_row["head_title"] else "Specialist")
        pos_id = f"{dept_id}:{title}"
    if not pos_id or ":" not in pos_id:
        raise ValueError("Target job opening (department:title) is required to hire")
    dept_id, role_title = pos_id.split(":", 1)
    if not company.db.execute("SELECT 1 FROM departments WHERE id=?", (dept_id,)).fetchone():
        raise ValueError(f"Unknown department: {dept_id}")

    # Ensure department seat & position exist so hire/assign/appoint always succeed cleanly
    company.ensure_department_seat(dept_id)
    if not company.db.execute("SELECT 1 FROM positions WHERE id=?", (pos_id,)).fetchone():
        company.create_position(
            actor,
            department_id=dept_id,
            title=role_title.strip(),
        )

    slug = re.sub(r"[^a-z0-9]+", "-", cand["display_name"].lower()).strip("-")[:24] or "hire"
    employee_id = f"{dept_id[:4]}-{slug}-{uuid.uuid4().hex[:5]}"

    attributes = {
        "personality_traits": cand.get("personality_traits") or [],
        "communication_style": cand.get("communication_style") or "",
        "work_style": cand.get("work_style") or "",
        "skills": cand.get("skills") or [],
        "recruited_by_profile_id": cand.get("generated_by_profile_id"),
        "recruited_by_model": cand.get("generated_by_model"),
        "candidate_id": candidate_id,
    }
    background = cand.get("background") or f"Recruited for {role_title} in {dept_id}."

    company.hire_employee(actor, employee_id, pos_id, cand["display_name"], attributes, background)
    strengths = list(dict.fromkeys((cand.get("personality_traits") or [])[:4] + (cand.get("skills") or [])[:4]))
    company.update_worker_profile(
        actor,
        employee_id,
        headline=cand.get("headline") or role_title,
        viewpoint=cand.get("viewpoint") or "",
        strengths=strengths,
        growth_focus=cand.get("growth_focus") or "",
        background=background,
        attributes=attributes,
    )

    sprite = _normalize_sprite(company, cand.get("sprite"), dept_id)
    company.set_worker_sprite(
        actor,
        employee_id,
        sprite_set=sprite["sprite_set"],
        body=sprite["body"],
        palette=sprite["palette"],
        accessories=sprite["accessories"],
    )

    # Assign into position & optionally appoint as department head
    company.assign_position(actor, pos_id, employee_id)
    if cand.get("assign_as_head"):
        company.appoint_head(actor, dept_id, employee_id)

    with company.tx():
        company.db.execute(
            "UPDATE recruiting_candidates SET status='hired', hired_employee_id=?, updated_at=? WHERE id=?",
            (employee_id, now().isoformat(), candidate_id),
        )
        company._event(
            "recruiting.candidate_hired",
            {
                "candidate_id": candidate_id,
                "employee_id": employee_id,
                "display_name": cand["display_name"],
                "department_id": dept_id,
                "position_id": pos_id,
                "assign_as_head": bool(cand.get("assign_as_head")),
            },
            actor_id=actor,
        )

    # Find their HQ room if one exists
    room_row = company.db.execute(
        "SELECT id FROM floorplan_rooms WHERE department_id=? LIMIT 1", (dept_id,)
    ).fetchone()
    room_id = room_row["id"] if room_row else None

    updated_cand = company.db.execute("SELECT * FROM recruiting_candidates WHERE id=?", (candidate_id,)).fetchone()
    return {
        "candidate": _serialize_candidate(updated_cand),
        "employee_id": employee_id,
        "room_id": room_id,
        "worker_card": company.worker_card(employee_id),
    }


_STOPWORDS = frozenset({
    "and", "the", "for", "with", "that", "this", "from", "into", "over", "each",
    "every", "their", "company", "department", "work", "all", "are", "not", "can",
})


def _score_candidate_for_department(cand: dict[str, Any], slot: dict[str, Any]) -> float:
    """Transparent multi-factor fit score (0..100) for choosing the best applicant for a department seat."""
    target_text = f"{slot.get('department_name', '')} {slot.get('title', '')} {slot.get('purpose', '')}".lower()
    target_tokens = {
        tok for tok in re.findall(r"[a-z0-9]{3,}", target_text) if tok not in _STOPWORDS
    }
    cand_text = " ".join([
        str(cand.get("headline") or ""),
        str(cand.get("background") or ""),
        str(cand.get("viewpoint") or ""),
        " ".join(cand.get("skills") or []),
        " ".join(cand.get("personality_traits") or []),
    ]).lower()
    cand_tokens = set(re.findall(r"[a-z0-9]{3,}", cand_text))
    overlap = len(target_tokens & cand_tokens)

    score = 0.0
    score += min(36.0, overlap * 4.5)
    score += min(24.0, len(cand.get("skills") or []) * 3.0)
    score += min(14.0, len(cand.get("personality_traits") or []) * 2.5)
    score += min(14.0, len(str(cand.get("background") or "").strip()) / 20.0)
    if cand.get("assign_as_head"):
        score += 8.0
    if str(cand.get("target_position_id") or "").lower() == str(slot.get("position_id") or "").lower():
        score += 4.0
    return round(min(100.0, score), 1)


def _generate_elite_candidates_for_slots(
    company,
    actor: str,
    slots: list[dict[str, Any]],
    *,
    existing_names: list[str],
    sprite_summary: list[dict[str, Any]],
    focus_notes: str = "",
    profile_id: str | None = None,
) -> dict[str, Any]:
    """Generate exactly 1 elite Department Head candidate per requested slot in clean batches with failover."""
    ranked_profiles, registry = select_ranked_active_models(company, preferred_profile_id=profile_id)
    valid_dept_ids = {s["department_id"] for s in slots}
    created_by_dept: dict[str, dict[str, Any]] = {}
    total_tokens = 0
    total_cost_cents = 0
    all_attempts: list[dict[str, Any]] = []
    last_pid = None
    last_model = None
    seen_names = {nm.lower() for nm in existing_names}

    batch_size = 5
    for start in range(0, len(slots), batch_size):
        batch = slots[start : start + batch_size]
        slot_descriptions = [
            {
                "department_id": s["department_id"],
                "department_name": s["department_name"],
                "position_id": s["position_id"],
                "title": s["title"],
                "assign_as_head": True,
                "mission": s.get("purpose", ""),
            }
            for s in batch
        ]
        prompt = (
            "You are the Executive Recruiting Director for FS-Corporation.\n"
            f"Generate EXACTLY {len(batch)} elite, top-tier Department Head candidate profiles — "
            "ONE absolute best candidate for EACH required operating department below.\n"
            "Each candidate MUST match one exact department_id and position_id from the list below with assign_as_head=true.\n"
            "Respond ONLY with a valid JSON object matching this exact schema (no markdown fences, no commentary):\n"
            '{"candidates": [{"display_name": "Full Name", "target_department_id": "dept_id", '
            '"target_position_id": "dept_id:Title", "assign_as_head": true, '
            '"headline": "Concise 1-line leadership specialty", "background": "2-sentence executive track record", '
            '"viewpoint": "1-sentence leadership philosophy", "growth_focus": "Next strategic milestone", '
            '"communication_style": "e.g. Direct & analytical", "work_style": "e.g. High-ownership leader", '
            '"personality_traits": ["Trait 1", "Trait 2", "Trait 3", "Trait 4"], '
            '"skills": ["Skill 1", "Skill 2", "Skill 3", "Skill 4", "Skill 5"], '
            '"sprite": {"sprite_set": "valid_set_id", "body": "valid_body", "palette": "valid_palette", '
            '"accessories": {"headwear": "...", "eyewear": "...", "badge": "..."}}}]}\n\n'
            f"Required operating department head seats (1 candidate per seat): {json.dumps(slot_descriptions)}\n"
            f"Valid sprite catalog (choose ONLY exact values from here): {json.dumps(sprite_summary)}\n"
            f"Avoid repeating these existing names: {json.dumps(list(seen_names)[:60])}\n"
            + (f"CEO Recruiting Focus Notes: {focus_notes.strip()[:400]}\n" if focus_notes and focus_notes.strip() else "")
        )

        llm_result = None
        raw_items = None
        batch_pid = None
        batch_model = None
        batch_attempts: list[dict[str, Any]] = []

        for candidate_prof in ranked_profiles:
            try_pid = candidate_prof["id"]
            try_body = candidate_prof.get("body") or {}
            try_provider = str(try_body.get("provider") or "").lower()
            overrides: dict[str, Any] = {
                "max_tokens": max(int(try_body.get("max_tokens") or 0), 4096),
                "thinking_level": "off",
            }
            if try_provider == "gemini":
                overrides["response_mime_type"] = "application/json"
            reg_copy = {
                "profiles": {
                    k: (dict(v, **overrides) if k == try_pid else v)
                    for k, v in registry.get("profiles", {}).items()
                }
            }
            try:
                res = company.invoke_model(try_pid, prompt, reg_copy)
                parsed = _extract_json_block(res.get("text") or "")
                items = parsed.get("candidates") if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else None)
                if not isinstance(items, list) or not items:
                    raise ValueError("AI model returned zero candidate profiles")
                llm_result = res
                raw_items = items
                batch_pid = try_pid
                batch_model = str(try_body.get("model") or try_pid)
                break
            except PermissionError:
                batch_attempts.append({"profile_id": try_pid, "status": 403, "error": "usage limit reached"})
                continue
            except LookupError as exc:
                batch_attempts.append({"profile_id": try_pid, "status": 404, "error": str(exc)[:220]})
                alt_model = _discover_fallback_model_id(try_body)
                if alt_model and alt_model != try_body.get("model"):
                    alt_overrides = dict(overrides, model=alt_model)
                    alt_reg = {
                        "profiles": {
                            k: (dict(v, **alt_overrides) if k == try_pid else v)
                            for k, v in registry.get("profiles", {}).items()
                        }
                    }
                    try:
                        res = company.invoke_model(try_pid, prompt, alt_reg)
                        parsed = _extract_json_block(res.get("text") or "")
                        items = parsed.get("candidates") if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else None)
                        if isinstance(items, list) and items:
                            llm_result = res
                            raw_items = items
                            batch_pid = try_pid
                            batch_model = alt_model
                            break
                    except Exception as alt_exc:
                        batch_attempts.append({"profile_id": f"{try_pid}({alt_model})", "status": 502, "error": str(alt_exc)[:220]})
                continue
            except httpx.HTTPStatusError as exc:
                code = exc.response.status_code if exc.response is not None else 502
                batch_attempts.append({"profile_id": try_pid, "status": code, "error": str(exc)[:220]})
                continue
            except (httpx.HTTPError, ValueError, RuntimeError, TimeoutError, OSError, NotImplementedError) as exc:
                batch_attempts.append({"profile_id": try_pid, "status": 502, "error": str(exc)[:220]})
                continue

        all_attempts.extend(batch_attempts)
        if llm_result is None or raw_items is None:
            if batch_attempts and all(a.get("status") == 403 for a in batch_attempts):
                raise PermissionError("All connected AI agent API profiles have reached their usage limit.")
            all_429 = bool(batch_attempts) and all(a.get("status") == 429 for a in batch_attempts)
            summary = "; ".join(f"{a['profile_id']} ({a['error']})" for a in batch_attempts[:4])
            raise ProviderGenerationError(
                f"All active AI model connections failed to generate operating candidates: {summary}",
                status_code=429 if all_429 else 502,
                attempts=all_attempts,
            )

        total_tokens += int(llm_result.get("usage_tokens") or 0)
        total_cost_cents += int(llm_result.get("cost_cents") or 0)
        last_pid = batch_pid
        last_model = batch_model

        # Match returned AI items cleanly to each slot in batch
        unmatched_items = [it for it in raw_items if isinstance(it, dict)]
        matched_pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
        used_item_idxs: set[int] = set()
        for slot in batch:
            found_idx = None
            for idx, raw_cand in enumerate(unmatched_items):
                if idx in used_item_idxs:
                    continue
                if str(raw_cand.get("target_department_id") or "").strip().lower() == slot["department_id"].lower():
                    found_idx = idx
                    break
            if found_idx is None:
                for idx in range(len(unmatched_items)):
                    if idx not in used_item_idxs:
                        found_idx = idx
                        break
            if found_idx is not None:
                used_item_idxs.add(found_idx)
                matched_pairs.append((slot, unmatched_items[found_idx]))
            else:
                # Keep faithful to AI output: if AI omitted a slot in this batch, skip and report honestly
                continue

        stamp = now().isoformat()
        with company.tx():
            for slot, raw_cand in matched_pairs:
                dept_id = slot["department_id"]
                pos_id = slot["position_id"]
                display_name = str(raw_cand.get("display_name") or "").strip()[:80] or f"{slot['department_name']} Lead"
                if display_name.lower() in seen_names:
                    display_name = f"{display_name} ({dept_id.title()})"
                seen_names.add(display_name.lower())

                headline = str(raw_cand.get("headline") or f"{slot['title']} — {slot['department_name']}").strip()[:160]
                background = str(
                    raw_cand.get("background")
                    or raw_cand.get("bio")
                    or f"Executive leader recruited to direct {slot['department_name']}."
                ).strip()[:600]
                viewpoint = str(raw_cand.get("viewpoint") or "Ship verifiable, high-craft outcomes.").strip()[:240]
                growth_focus = str(raw_cand.get("growth_focus") or f"Scale {slot['department_name']} excellence").strip()[:160]
                comm_style = str(raw_cand.get("communication_style") or "Clear and executive").strip()[:120]
                work_style = str(raw_cand.get("work_style") or "High-ownership leader").strip()[:120]
                traits = _clean_str_list(raw_cand.get("personality_traits"), max_items=8, max_len=50) or [
                    "Decisive", "Analytical", "Collaborative", "Accountable"
                ]
                skills = _clean_str_list(raw_cand.get("skills"), max_items=12, max_len=60) or [
                    slot["title"], f"{slot['department_name']} Operations"
                ]
                sprite = _normalize_sprite(company, raw_cand.get("sprite"), dept_id)

                cid = f"cand-{uuid.uuid4().hex[:12]}"
                company.db.execute(
                    """INSERT INTO recruiting_candidates(
                         id, created_at, updated_at, created_by, status,
                         display_name, target_department_id, target_position_id, assign_as_head,
                         headline, background, viewpoint, growth_focus,
                         communication_style, work_style,
                         personality_json, skills_json, sprite_json,
                         generated_by_profile_id, generated_by_model, hired_employee_id)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        cid, stamp, stamp, actor, "draft",
                        display_name, dept_id, pos_id, 1,
                        headline, background, viewpoint, growth_focus,
                        comm_style, work_style,
                        canonical(traits), canonical(skills), canonical(sprite),
                        batch_pid, batch_model, None,
                    ),
                )
                row = company.db.execute("SELECT * FROM recruiting_candidates WHERE id=?", (cid,)).fetchone()
                created_by_dept[dept_id] = _serialize_candidate(row)

    return {
        "created_by_dept": created_by_dept,
        "usage_tokens": total_tokens,
        "cost_cents": total_cost_cents,
        "profile_id": last_pid,
        "model_used": last_model,
        "failover_attempts": all_attempts,
    }


def quick_hire_all_operating_seats(
    company,
    actor: str,
    *,
    profile_id: str | None = None,
    focus_notes: str = "",
) -> dict[str, Any]:
    """Hire the absolute best candidates for the minimum seats required for ALL departments to operate.

    Minimum operating staffing = 1 seated Department Head per non-retired department (so every
    department in HQ can accept dispatches, run cross-department work, and pass independent QC).
    For each vacant operating department seat:
      1) Evaluates any existing draft recruiting applicants targeting that department and picks
         the highest-scoring best fit.
      2) For every remaining vacant operating department seat with no draft applicant, invokes
         the best active AI model (with multi-provider failover; fail-closed if disconnected) to
         synthesize the single strongest Department Head candidate.
      3) Ensures every department seat exists, activates dormant departments so they can operate
         immediately, and hires every winner with full traits, skills, and validated 3D sprite.
    """
    company._hr_or_ceo(actor)
    openings_before = list_openings(company)
    vacant_operating = list(openings_before.get("minimum_operating_openings") or [])
    total_depts = int(openings_before.get("total_departments") or 0)

    if not vacant_operating:
        return {
            "already_staffed": True,
            "hired": [],
            "hired_count": 0,
            "from_existing_applicants": 0,
            "ai_generated_count": 0,
            "remaining_vacant_operating_seats": 0,
            "total_departments": total_depts,
            "operating_departments": total_depts,
            "profile_id": None,
            "model_used": None,
            "usage_tokens": 0,
            "cost_cents": 0,
            "failover_attempts": [],
            "message": f"All {total_depts} departments already have seated Department Heads operating.",
        }

    # 1) Score & pick the single best existing draft applicant for any vacant operating seat
    drafts = list_candidates(company, status="draft").get("candidates", [])
    used_draft_ids: set[str] = set()
    plan: list[dict[str, Any]] = []
    ai_needed_slots: list[dict[str, Any]] = []

    for slot in vacant_operating:
        dept_id = slot["department_id"]
        matching = [
            c for c in drafts
            if c["id"] not in used_draft_ids
            and str(c.get("target_department_id") or "").strip().lower() == dept_id.lower()
        ]
        if matching:
            scored = sorted(
                ((_score_candidate_for_department(c, slot), len(c.get("skills") or []), len(c.get("background") or ""), c) for c in matching),
                key=lambda item: (item[0], item[1], item[2], item[3].get("created_at") or ""),
                reverse=True,
            )
            best_score, _, _, best_cand = scored[0]
            used_draft_ids.add(best_cand["id"])
            plan.append({
                "slot": slot,
                "candidate": best_cand,
                "selection_source": "best_existing_applicant",
                "fit_score": best_score,
                "competing_applicants": len(matching),
            })
        else:
            ai_needed_slots.append(slot)

    # 2) AI-generate 1 elite candidate per remaining vacant operating department seat
    gen_meta = {
        "created_by_dept": {},
        "usage_tokens": 0,
        "cost_cents": 0,
        "profile_id": None,
        "model_used": None,
        "failover_attempts": [],
    }
    if ai_needed_slots:
        existing_names = [
            r["display_name"]
            for r in company.db.execute("SELECT display_name FROM employees WHERE status='active'")
        ] + [c["display_name"] for c in drafts]
        sprite_sets = company.list_sprite_sets().get("sprite_sets", [])
        sprite_summary = [
            {
                "id": s["id"],
                "bodies": s.get("body") or s.get("bodies") or [],
                "palettes": s.get("allowed_palettes") or s.get("palettes") or [],
                "accessories": s.get("layers") or s.get("accessories") or {},
            }
            for s in sprite_sets
        ]
        gen_meta = _generate_elite_candidates_for_slots(
            company,
            actor,
            ai_needed_slots,
            existing_names=existing_names,
            sprite_summary=sprite_summary,
            focus_notes=focus_notes,
            profile_id=profile_id,
        )
        for slot in ai_needed_slots:
            cand = gen_meta["created_by_dept"].get(slot["department_id"])
            if cand:
                plan.append({
                    "slot": slot,
                    "candidate": cand,
                    "selection_source": "ai_generated_best",
                    "fit_score": _score_candidate_for_department(cand, slot),
                    "competing_applicants": 1,
                })

    # 3) Activate dormant departments & hire each winning candidate into its operating head seat
    hired_records: list[dict[str, Any]] = []
    from_existing = 0
    ai_generated = 0

    for item in plan:
        slot = item["slot"]
        cand = item["candidate"]
        dept_id = slot["department_id"]
        company.ensure_department_seat(dept_id)
        dept_row = company.db.execute(
            "SELECT status, initially_active FROM departments WHERE id=?", (dept_id,)
        ).fetchone()
        if dept_row and (dept_row["status"] == "dormant" or not dept_row["initially_active"]):
            company.update_department(actor, dept_id, status="active", initially_active=True)

        hire_out = hire_candidate(
            company,
            actor,
            cand["id"],
            overrides={
                "target_department_id": dept_id,
                "target_position_id": slot["position_id"],
                "assign_as_head": True,
            },
        )
        if item["selection_source"] == "best_existing_applicant":
            from_existing += 1
        else:
            ai_generated += 1
        hired_records.append({
            "candidate_id": cand["id"],
            "employee_id": hire_out["employee_id"],
            "display_name": cand["display_name"],
            "department_id": dept_id,
            "department_name": slot["department_name"],
            "position_id": slot["position_id"],
            "title": slot["title"],
            "room_id": hire_out.get("room_id"),
            "selection_source": item["selection_source"],
            "fit_score": item["fit_score"],
            "competing_applicants": item["competing_applicants"],
        })

    openings_after = list_openings(company)
    remaining = int(openings_after.get("minimum_operating_vacant_count") or 0)
    operating_after = int(openings_after.get("operating_departments") or 0)

    with company.tx():
        company._event(
            "recruiting.quick_hire_all_completed",
            {
                "hired_count": len(hired_records),
                "from_existing_applicants": from_existing,
                "ai_generated_count": ai_generated,
                "departments_staffed": [h["department_id"] for h in hired_records],
                "remaining_vacant_operating_seats": remaining,
                "profile_id": gen_meta.get("profile_id"),
                "model_used": gen_meta.get("model_used"),
                "usage_tokens": gen_meta.get("usage_tokens") or 0,
                "cost_cents": gen_meta.get("cost_cents") or 0,
            },
            actor_id=actor,
        )

    return {
        "already_staffed": False,
        "hired": hired_records,
        "hired_count": len(hired_records),
        "from_existing_applicants": from_existing,
        "ai_generated_count": ai_generated,
        "remaining_vacant_operating_seats": remaining,
        "total_departments": int(openings_after.get("total_departments") or total_depts),
        "operating_departments": operating_after,
        "profile_id": gen_meta.get("profile_id"),
        "model_used": gen_meta.get("model_used"),
        "usage_tokens": gen_meta.get("usage_tokens") or 0,
        "cost_cents": gen_meta.get("cost_cents") or 0,
        "failover_attempts": gen_meta.get("failover_attempts") or [],
    }


_FIRST_NAMES = (
    "Alex", "Morgan", "Taylor", "Jordan", "Riley", "Avery", "Casey", "Quinn",
    "Cameron", "Reese", "Rowan", "Sage", "Devon", "Harper", "Skyler", "Kendall",
    "Nadia", "Mateo", "Zara", "Owen", "Mei", "Samir", "Tessa", "Darius",
    "Keiko", "Rafael", "Freya", "Kieran", "Sienna", "Malik", "Amina", "Leo",
    "Celine", "Hector", "Iris", "Callum", "Yuki", "Tariq", "Maren", "Ezra",
    "Paloma", "Gideon", "Leila", "Jonas", "Vera", "Nikhil", "Bryn", "Soren",
)
_LAST_NAMES = (
    "Chen", "Patel", "Reyes", "Kim", "Okafor", "Lindqvist", "Morales", "Tanaka",
    "Bauer", "Haddad", "Kowalski", "Santos", "Bennett", "Nolan", "Alvarez", "Chandra",
    "Mercer", "Vargas", "Sato", "Sterling", "Delgado", "Bhatia", "Keller", "Novak",
    "Cho", "Gallagher", "Ferreira", "Mensah", "Rosenthal", "Sorensen", "Kapoor", "Vega",
)


def _pick_unique_name(seen_lower: set[str], seed_index: int) -> str:
    total = len(_FIRST_NAMES) * len(_LAST_NAMES)
    for offset in range(total):
        idx = (seed_index + offset) % total
        first = _FIRST_NAMES[idx % len(_FIRST_NAMES)]
        last = _LAST_NAMES[(idx // len(_FIRST_NAMES) + idx) % len(_LAST_NAMES)]
        candidate = f"{first} {last}"
        if candidate.lower() not in seen_lower:
            seen_lower.add(candidate.lower())
            return candidate
    suffix = uuid.uuid4().hex[:4].upper()
    fallback = f"Specialist {suffix}"
    seen_lower.add(fallback.lower())
    return fallback


def _create_blueprint_candidate_for_slot(
    company,
    actor: str,
    slot: dict[str, Any],
    *,
    seen_names: set[str],
    seed_index: int,
    blueprint_by_pos: dict[str, dict[str, Any]],
    blueprint_head_by_dept: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Create a rich, role-grounded draft candidate for any open position (head or specialist)."""
    dept_id = str(slot["department_id"])
    dept_name = str(slot.get("department_name") or dept_id.title())
    pos_id = str(slot["position_id"])
    title = str(slot.get("title") or "Specialist")
    is_head = bool(slot.get("is_head"))
    purpose = str(slot.get("purpose") or f"Deliver core {dept_name} outcomes.").strip()

    bp = blueprint_by_pos.get(pos_id)
    if not bp and is_head:
        bp = blueprint_head_by_dept.get(dept_id)

    if bp and bp["display_name"].lower() not in seen_names:
        display_name = bp["display_name"]
        seen_names.add(display_name.lower())
    else:
        display_name = _pick_unique_name(seen_names, seed_index)

    headline = f"{title} — {dept_name}"
    background = (
        bp["background"]
        if bp and bp.get("background")
        else f"Experienced {title} in {dept_name}. Focused on: {purpose[:220]}"
    )
    viewpoint = (
        f"Keep {dept_name} deliverables verifiable, timely, and aligned with owner goals."
        if is_head
        else f"Execute high-craft {title.lower()} work cleanly and surface blockers early."
    )
    growth_focus = f"Elevate {dept_name} capability in {title.lower()}"
    comm_style = "Clear, structured, and executive" if is_head else "Concise, proactive, and collaborative"
    work_style = "High-ownership leader" if is_head else "Methodical specialist"
    traits = (
        ["Decisive", "Accountable", "Collaborative", "Analytical"]
        if is_head
        else ["Detail-oriented", "Reliable", "Collaborative", "Adaptable"]
    )
    skills = list(dict.fromkeys([
        title,
        f"{dept_name} Operations",
        "Quality Standards",
        "Cross-Team Coordination",
    ]))
    sprite_raw = bp.get("sprite") if bp else None
    sprite = _normalize_sprite(company, sprite_raw, dept_id)
    # Vary palette deterministically across team members so sprites look distinct in 3D HQ
    if not sprite_raw:
        sets = {s["id"]: s for s in company.list_sprite_sets().get("sprite_sets", [])}
        spec = sets.get(sprite["sprite_set"]) or {}
        palettes = spec.get("allowed_palettes") or spec.get("palettes") or [sprite["palette"]]
        bodies = spec.get("body") or spec.get("bodies") or [sprite["body"]]
        sprite["palette"] = palettes[seed_index % len(palettes)]
        sprite["body"] = bodies[seed_index % len(bodies)]

    cid = f"cand-{uuid.uuid4().hex[:12]}"
    stamp = now().isoformat()
    with company.tx():
        company.db.execute(
            """INSERT INTO recruiting_candidates(
                 id, created_at, updated_at, created_by, status,
                 display_name, target_department_id, target_position_id, assign_as_head,
                 headline, background, viewpoint, growth_focus,
                 communication_style, work_style,
                 personality_json, skills_json, sprite_json,
                 generated_by_profile_id, generated_by_model, hired_employee_id)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                cid, stamp, stamp, actor, "draft",
                display_name, dept_id, pos_id, 1 if is_head else 0,
                headline[:160], background[:600], viewpoint[:240], growth_focus[:160],
                comm_style[:120], work_style[:120],
                canonical(traits), canonical(skills), canonical(sprite),
                "blueprint-starter", "deterministic-roster", None,
            ),
        )
        row = company.db.execute("SELECT * FROM recruiting_candidates WHERE id=?", (cid,)).fetchone()
    return _serialize_candidate(row)


def fill_all_open_positions(
    company,
    actor: str,
    *,
    department_id: str | None = None,
    include_heads: bool = True,
    include_dormant: bool = True,
    use_ai: bool = True,
    auto_certify_onboarding: bool = True,
    profile_id: str | None = None,
    focus_notes: str = "",
) -> dict[str, Any]:
    """One-click hiring for EVERY open position (both department heads and team roles).

    - Optionally scoped to a single *department_id*.
    - Reuses matching draft applicants first.
    - Uses connected AI model batches for remaining slots when *use_ai* is True and an AI
      connection is available, gracefully falling back to curated role-grounded roster
      profiles (honestly labeled as ``blueprint_starter``) when offline or if a provider fails.
    - Activates dormant departments (when *include_dormant* is True), appoints heads,
      assigns positions, styles 3D sprites, and optionally completes auditable onboarding
      study + independent HR/CEO certification so every new hire can work immediately.
    """
    from company.auto_bootstrap import WORKFORCE_BLUEPRINT
    from company.project_wizard import _certify_employee_onboarding

    company._hr_or_ceo(actor)
    company.bootstrap_starter_workspace(actor)
    company.seed_career_ladders()

    openings_before = list_openings(company)
    raw_vacant = list(openings_before.get("vacant_openings") or [])
    if department_id and str(department_id).strip():
        target_d = str(department_id).strip()
        raw_vacant = [o for o in raw_vacant if str(o.get("department_id") or "") == target_d]
    if not include_heads:
        raw_vacant = [o for o in raw_vacant if not o.get("is_head")]

    # Sort heads first so every department head is seated before team roles
    vacant_slots = sorted(
        raw_vacant,
        key=lambda o: (0 if o.get("is_head") else 1, str(o.get("department_id") or ""), str(o.get("position_id") or "")),
    )
    if not vacant_slots:
        total_emps = int(company.db.execute("SELECT COUNT(*) FROM employees WHERE status='active'").fetchone()[0])
        return {
            "already_staffed": True,
            "hired": [],
            "hired_count": 0,
            "heads_filled": 0,
            "positions_filled": 0,
            "from_existing_applicants": 0,
            "ai_generated_count": 0,
            "blueprint_generated_count": 0,
            "certified_count": 0,
            "remaining_vacant_count": 0,
            "total_employees": total_emps,
            "detail": "All open positions are already filled.",
        }

    drafts = list_candidates(company, status="draft").get("candidates", [])
    used_draft_ids: set[str] = set()
    plan: list[dict[str, Any]] = []
    unfilled_slots: list[dict[str, Any]] = []

    for slot in vacant_slots:
        pid = str(slot.get("position_id") or "").lower()
        did = str(slot.get("department_id") or "").lower()
        exact = [
            c for c in drafts
            if c["id"] not in used_draft_ids
            and str(c.get("target_position_id") or "").strip().lower() == pid
        ]
        dept_match = exact or [
            c for c in drafts
            if c["id"] not in used_draft_ids
            and str(c.get("target_department_id") or "").strip().lower() == did
        ]
        if dept_match:
            scored = sorted(
                ((_score_candidate_for_department(c, slot), c) for c in dept_match),
                key=lambda x: x[0],
                reverse=True,
            )
            best_score, best_cand = scored[0]
            used_draft_ids.add(best_cand["id"])
            plan.append({
                "slot": slot,
                "candidate": best_cand,
                "selection_source": "best_existing_applicant",
                "fit_score": best_score,
            })
        else:
            unfilled_slots.append(slot)

    existing_names = {
        str(r["display_name"]).strip().lower()
        for r in company.db.execute("SELECT display_name FROM employees")
    } | {str(c.get("display_name") or "").strip().lower() for c in drafts}

    ai_generated_by_pos: dict[str, dict[str, Any]] = {}
    ai_meta: dict[str, Any] = {"usage_tokens": 0, "cost_cents": 0, "profile_id": None, "model_used": None}
    # If AI is enabled & connected, use AI for up to 15 head/priority seats cleanly, then starter blueprint for any remainder or offline
    if use_ai and unfilled_slots:
        conn = api_connection_status(company)
        if conn.get("connected"):
            head_slots = [s for s in unfilled_slots if s.get("is_head")]
            if head_slots:
                sprite_sets = company.list_sprite_sets().get("sprite_sets", [])
                sprite_summary = [
                    {
                        "id": s["id"],
                        "bodies": s.get("body") or s.get("bodies") or [],
                        "palettes": s.get("allowed_palettes") or s.get("palettes") or [],
                        "accessories": s.get("layers") or s.get("accessories") or {},
                    }
                    for s in sprite_sets
                ]
                try:
                    gen = _generate_elite_candidates_for_slots(
                        company,
                        actor,
                        head_slots,
                        existing_names=list(existing_names),
                        sprite_summary=sprite_summary,
                        focus_notes=focus_notes,
                        profile_id=profile_id,
                    )
                    ai_meta = gen
                    for s in head_slots:
                        c = gen["created_by_dept"].get(s["department_id"])
                        if c:
                            ai_generated_by_pos[s["position_id"]] = c
                            existing_names.add(str(c.get("display_name") or "").strip().lower())
                except Exception:
                    pass

    blueprint_by_pos = {spec["position_id"]: spec for spec in WORKFORCE_BLUEPRINT}
    blueprint_head_by_dept = {spec["department_id"]: spec for spec in WORKFORCE_BLUEPRINT if spec.get("is_head")}

    for idx, slot in enumerate(unfilled_slots):
        ai_cand = ai_generated_by_pos.get(slot["position_id"])
        if ai_cand:
            plan.append({
                "slot": slot,
                "candidate": ai_cand,
                "selection_source": "ai_generated_best",
                "fit_score": _score_candidate_for_department(ai_cand, slot),
            })
        else:
            bp_cand = _create_blueprint_candidate_for_slot(
                company,
                actor,
                slot,
                seen_names=existing_names,
                seed_index=idx + len(existing_names),
                blueprint_by_pos=blueprint_by_pos,
                blueprint_head_by_dept=blueprint_head_by_dept,
            )
            plan.append({
                "slot": slot,
                "candidate": bp_cand,
                "selection_source": "blueprint_starter",
                "fit_score": _score_candidate_for_department(bp_cand, slot),
            })

    hired_records: list[dict[str, Any]] = []
    heads_filled = 0
    positions_filled = 0
    from_existing = 0
    ai_generated = 0
    blueprint_generated = 0
    certified_count = 0

    for item in plan:
        slot = item["slot"]
        cand = item["candidate"]
        dept_id = slot["department_id"]
        is_head = bool(slot.get("is_head"))
        company.ensure_department_seat(dept_id)
        if include_dormant:
            dept_row = company.db.execute(
                "SELECT status, initially_active FROM departments WHERE id=?", (dept_id,)
            ).fetchone()
            if dept_row and (dept_row["status"] == "dormant" or not dept_row["initially_active"]):
                company.update_department(actor, dept_id, status="active", initially_active=True)

        hire_out = hire_candidate(
            company,
            actor,
            cand["id"],
            overrides={
                "target_department_id": dept_id,
                "target_position_id": slot["position_id"],
                "assign_as_head": is_head,
            },
        )
        emp_id = hire_out["employee_id"]
        if auto_certify_onboarding:
            done_skills = _certify_employee_onboarding(company, actor, emp_id)
            if done_skills:
                certified_count += 1

        if is_head:
            heads_filled += 1
        else:
            positions_filled += 1
        src = item["selection_source"]
        if src == "best_existing_applicant":
            from_existing += 1
        elif src == "ai_generated_best":
            ai_generated += 1
        else:
            blueprint_generated += 1

        hired_records.append({
            "candidate_id": cand["id"],
            "employee_id": emp_id,
            "display_name": cand["display_name"],
            "department_id": dept_id,
            "department_name": slot["department_name"],
            "position_id": slot["position_id"],
            "title": slot["title"],
            "is_head": is_head,
            "room_id": hire_out.get("room_id"),
            "selection_source": src,
        })

    openings_after = list_openings(company)
    remaining = int(openings_after.get("vacant_count") or 0)
    total_emps = int(company.db.execute("SELECT COUNT(*) FROM employees WHERE status='active'").fetchone()[0])

    with company.tx():
        company._event(
            "recruiting.fill_all_open_positions_completed",
            {
                "department_id": department_id,
                "hired_count": len(hired_records),
                "heads_filled": heads_filled,
                "positions_filled": positions_filled,
                "from_existing_applicants": from_existing,
                "ai_generated_count": ai_generated,
                "blueprint_generated_count": blueprint_generated,
                "certified_count": certified_count,
                "remaining_vacant_count": remaining,
                "total_employees": total_emps,
            },
            actor_id=actor,
        )

    return {
        "already_staffed": False,
        "hired": hired_records,
        "hired_count": len(hired_records),
        "heads_filled": heads_filled,
        "positions_filled": positions_filled,
        "from_existing_applicants": from_existing,
        "ai_generated_count": ai_generated,
        "blueprint_generated_count": blueprint_generated,
        "certified_count": certified_count,
        "remaining_vacant_count": remaining,
        "total_employees": total_emps,
        "profile_id": ai_meta.get("profile_id"),
        "model_used": ai_meta.get("model_used"),
        "usage_tokens": ai_meta.get("usage_tokens") or 0,
        "cost_cents": ai_meta.get("cost_cents") or 0,
        "detail": (
            f"Filled {len(hired_records)} open position(s) "
            f"({heads_filled} head(s), {positions_filled} team role(s)). "
            + (f"Certified onboarding for {certified_count} hire(s). " if certified_count else "")
            + f"{total_emps} total active staff."
        ),
    }


def list_employee_interactions(company, employee_id: str, limit: int = 20) -> dict[str, Any]:
    company.employee(employee_id)  # validates employee exists
    cap = max(1, min(100, int(limit)))
    rows = [
        dict(r)
        for r in company.db.execute(
            """SELECT id, employee_id, room_id, department_id, actor, prompt, response,
                      profile_id, model, cost_cents, usage_tokens, created_at
               FROM employee_interactions
               WHERE employee_id=?
               ORDER BY created_at DESC LIMIT ?""",
            (employee_id, cap),
        )
    ]
    rows.reverse()
    return {"employee_id": employee_id, "interactions": rows}


def interact_with_employee(
    company,
    actor: str,
    employee_id: str,
    message: str,
    *,
    profile_id: str | None = None,
) -> dict[str, Any]:
    """Direct interactive conversation with an employee inside the 3D HQ window."""
    company._hr_or_ceo(actor)
    clean_msg = str(message or "").strip()
    if not clean_msg:
        raise ValueError("Message cannot be empty")
    if len(clean_msg) > 2000:
        raise ValueError("Message must be 2000 characters or fewer")

    card = company.worker_card(employee_id)
    ident = card["identity"]
    pos_id = ident.get("position_id") or ""
    dept_id = pos_id.split(":", 1)[0] if ":" in pos_id else None
    role_title = pos_id.split(":", 1)[1] if ":" in pos_id else "Specialist"

    room_row = (
        company.db.execute("SELECT id, label FROM floorplan_rooms WHERE department_id=? LIMIT 1", (dept_id,)).fetchone()
        if dept_id
        else None
    )
    room_id = room_row["id"] if room_row else None
    room_detail = company.room_detail(room_id) if room_id else None

    preferred_pid = profile_id
    if not preferred_pid:
        resolved = card.get("assigned_model") or {}
        if resolved.get("profile_id"):
            preferred_pid = resolved["profile_id"]
    ranked_profiles, registry = select_ranked_active_models(company, preferred_profile_id=preferred_pid)
    best_profile = ranked_profiles[0]
    chosen_pid = best_profile["id"]
    chosen_model = str((best_profile.get("body") or {}).get("model") or chosen_pid)

    traits = card.get("personality_traits") or []
    skills = list(dict.fromkeys((card.get("custom_skills") or []) + [s["name"] for s in card.get("skills", [])]))
    room_tasks = [
        {"id": t.get("id"), "title": t.get("title") or t.get("description") or t.get("id"), "status": t.get("status")}
        for t in (room_detail.get("tasks", []) if room_detail else [])[:6]
    ]
    room_meetings = [
        {"kind": m.get("kind"), "title": m.get("title"), "status": m.get("status")}
        for m in (room_detail.get("meetings", []) if room_detail else [])[:5]
    ]
    prior = card.get("recent_interactions", [])[-4:]
    history_lines = [
        f"- CEO: {p['prompt']}\n  {ident['display_name']}: {p['response']}" for p in prior
    ]

    responsibilities = card.get("responsibilities") or []
    guidelines = card.get("operating_guidelines") or []
    principles = card.get("decision_principles") or []
    tools = card.get("tools") or []
    persona_extras = []
    if ident.get("viewpoint"):
        persona_extras.append(f"Viewpoint: {ident['viewpoint']}")
    if card.get("seniority"):
        persona_extras.append(f"Seniority: {card['seniority']}")
    if responsibilities:
        persona_extras.append("Responsibilities: " + "; ".join(responsibilities[:8]))
    if guidelines:
        persona_extras.append("Operating guidelines (advisory persona notes): " + "; ".join(guidelines[:8]))
    if principles:
        persona_extras.append("Decision principles: " + "; ".join(principles[:6]))
    if tools:
        persona_extras.append("Preferred tools/capabilities (advisory only): " + ", ".join(tools[:10]))

    prompt = (
        f"You are {ident['display_name']}, {role_title} in the {dept_id or 'company'} department of FS-Corporation.\n"
        f"Headline: {ident.get('headline') or role_title}\n"
        f"Background: {ident.get('background') or ''}\n"
        f"Personality traits: {', '.join(traits) if traits else 'Focused, collaborative, analytical'}\n"
        f"Communication style: {card.get('communication_style') or 'Direct and helpful'}\n"
        f"Work style: {card.get('work_style') or 'Execution-focused'}\n"
        f"Skills: {', '.join(skills) if skills else role_title}\n"
        + ("\n".join(persona_extras) + "\n" if persona_extras else "")
        + f"Confirmed room tasks right now: {json.dumps(room_tasks)}\n"
        f"Confirmed room meetings/requests right now: {json.dumps(room_meetings)}\n"
        + ("Recent conversation:\n" + "\n".join(history_lines) + "\n" if history_lines else "")
        + "\nRules: Respond concisely (2-5 sentences) in character with your role, personality, and confirmed tasks/meetings. "
        "Do NOT fabricate completed tasks or revenue that are not listed above. "
        "You are an advisor/employee and cannot alter company policy or bypass CEO approvals; root company policy always overrides employee persona notes.\n\n"
        f"CEO message to you inside your 3D HQ room: {clean_msg}"
    )

    llm_result = None
    attempts: list[dict[str, Any]] = []
    for candidate_prof in ranked_profiles:
        try_pid = candidate_prof["id"]
        try_body = candidate_prof.get("body") or {}
        try:
            llm_result = company.invoke_model(try_pid, prompt, registry)
            chosen_pid = try_pid
            chosen_model = str(try_body.get("model") or try_pid)
            break
        except PermissionError:
            attempts.append({"profile_id": try_pid, "status": 403, "error": "usage limit reached"})
            continue
        except LookupError as exc:
            attempts.append({"profile_id": try_pid, "status": 404, "error": str(exc)[:220]})
            alt_model = _discover_fallback_model_id(try_body)
            if alt_model and alt_model != try_body.get("model"):
                alt_reg = {
                    "profiles": {
                        k: (dict(v, model=alt_model) if k == try_pid else v)
                        for k, v in registry.get("profiles", {}).items()
                    }
                }
                try:
                    llm_result = company.invoke_model(try_pid, prompt, alt_reg)
                    chosen_pid = try_pid
                    chosen_model = alt_model
                    break
                except Exception as alt_exc:
                    attempts.append({"profile_id": f"{try_pid}({alt_model})", "status": 502, "error": str(alt_exc)[:220]})
            continue
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code if exc.response is not None else 502
            attempts.append({"profile_id": try_pid, "status": code, "error": str(exc)[:220]})
            continue
        except (httpx.HTTPError, ValueError, RuntimeError, TimeoutError, OSError, NotImplementedError) as exc:
            attempts.append({"profile_id": try_pid, "status": 502, "error": str(exc)[:220]})
            continue

    if llm_result is None:
        if attempts and all(a.get("status") == 403 for a in attempts):
            raise PermissionError("All connected AI agent API profiles have reached their usage limit.")
        all_429 = bool(attempts) and all(a.get("status") == 429 for a in attempts)
        summary = "; ".join(f"{a['profile_id']} ({a['error']})" for a in attempts[:4])
        raise ProviderGenerationError(
            f"All active AI model connections failed for employee interaction: {summary}",
            status_code=429 if all_429 else 502,
            attempts=attempts,
        )
    reply_text = str(llm_result.get("text") or "").strip() or "Understood — I'll review this with the team."
    cost_cents = int(llm_result.get("cost_cents") or 0)
    usage_tokens = int(llm_result.get("usage_tokens") or 0)
    interaction_id = f"int-{uuid.uuid4().hex[:12]}"
    stamp = now().isoformat()

    with company.tx():
        company.db.execute(
            """INSERT INTO employee_interactions(
                 id, employee_id, room_id, department_id, actor, prompt, response,
                 profile_id, model, cost_cents, usage_tokens, created_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                interaction_id, employee_id, room_id, dept_id, actor, clean_msg, reply_text,
                chosen_pid, chosen_model, cost_cents, usage_tokens, stamp,
            ),
        )
        company._event(
            "employee.interaction",
            {
                "id": interaction_id,
                "employee_id": employee_id,
                "employee_name": ident["display_name"],
                "room_id": room_id,
                "department_id": dept_id,
                "profile_id": chosen_pid,
                "model": chosen_model,
                "cost_cents": cost_cents,
                "usage_tokens": usage_tokens,
                "summary": reply_text[:140],
            },
            actor_id=actor,
        )

    interaction = dict(
        company.db.execute("SELECT * FROM employee_interactions WHERE id=?", (interaction_id,)).fetchone()
    )
    return {
        "interaction": interaction,
        "employee_id": employee_id,
        "employee_name": ident["display_name"],
        "room_id": room_id,
        "department_id": dept_id,
        "reply": reply_text,
        "profile_id": chosen_pid,
        "model": chosen_model,
        "cost_cents": cost_cents,
        "usage_tokens": usage_tokens,
    }
