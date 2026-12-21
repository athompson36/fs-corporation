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
    "tts", "transcribe", "whisper", "embedding", "embed", "imagen",
    "veo", "audio", "realtime", "moderation", "dall-e", "babbage", "davinci",
    "aqa", "bisect", "robotics", "computer-use", "customtools",
)


def _discover_fallback_model_id(body: dict[str, Any]) -> str | None:
    """When a configured model id returns 404, query the provider /models catalog for a live text model."""
    provider = str(body.get("provider") or "").lower()
    if provider not in ("gemini", "anthropic", "openai", "openai-compatible"):
        return None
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
        and not any(bad in m.lower() for bad in _NON_CHAT_MODEL_TOKENS)
    ]
    if not models:
        return None
    if provider == "gemini":
        concrete = [m for m in models if "gemini-" in m.lower() and not m.lower().endswith("-latest")]
        flash_pool = [m for m in concrete if "flash" in m.lower() and "lite" not in m.lower()]
        pool = flash_pool or concrete or models
        # Prefer flash models with generous quota (e.g. gemini-3-flash-preview) ahead of -latest aliases
        pool.sort(key=lambda s: ("preview" in s.lower(), "flash" in s.lower(), s), reverse=True)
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
    """Higher tuple sorts first: prefer stable flagship production models over preview tiers."""
    body = profile.get("body") or {}
    provider = str(body.get("provider") or "").lower()
    model = str(body.get("model") or "").lower()
    is_stable = 0 if any(tok in model for tok in ("preview", "-exp", "experimental")) else 1
    tier = 40
    if any(k in model for k in ("claude-opus", "claude-sonnet-5", "claude-sonnet-4", "gemini-2.5-pro", "gpt-5", "o3", "gpt-4.1", "gemini-3")):
        tier = 100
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
    """List all active departments, vacant head seats, vacant positions, and filled positions."""
    depts = [
        dict(r)
        for r in company.db.execute(
            """SELECT id, name, head_title, mission, room_type, status
               FROM departments
               WHERE status='active'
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
    all_positions: list[dict[str, Any]] = []
    seen_pos = set()

    for d in depts:
        did = d["id"]
        seat = seats.get(did)
        head_title = (seat.get("title") if seat else None) or d.get("head_title") or "Department Head"
        head_pos_id = f"{did}:{head_title}"
        head_filled = bool(seat and seat.get("status") == "filled" and seat.get("principal_id"))
        if not head_filled:
            openings.append({
                "opening_id": f"head:{did}",
                "department_id": did,
                "department_name": d["name"],
                "position_id": head_pos_id,
                "title": head_title,
                "purpose": d.get("mission") or f"Lead {d['name']}",
                "is_head": True,
                "vacant": True,
                "incumbent_count": len(emp_by_pos.get(head_pos_id, [])),
            })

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
        head_title = d.get("head_title") or "Department Head"
        head_pos_id = f"{did}:{head_title}"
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
                "vacant": len(incumbents) == 0,
                "incumbent_count": len(incumbents),
            })

    return {
        "vacant_openings": openings,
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

    # Ensure position exists in positions table so assign_position succeeds cleanly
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

    prompt = (
        f"You are {ident['display_name']}, {role_title} in the {dept_id or 'company'} department of FS-Corporation.\n"
        f"Headline: {ident.get('headline') or role_title}\n"
        f"Background: {ident.get('background') or ''}\n"
        f"Personality traits: {', '.join(traits) if traits else 'Focused, collaborative, analytical'}\n"
        f"Communication style: {card.get('communication_style') or 'Direct and helpful'}\n"
        f"Work style: {card.get('work_style') or 'Execution-focused'}\n"
        f"Skills: {', '.join(skills) if skills else role_title}\n"
        f"Confirmed room tasks right now: {json.dumps(room_tasks)}\n"
        f"Confirmed room meetings/requests right now: {json.dumps(room_meetings)}\n"
        + ("Recent conversation:\n" + "\n".join(history_lines) + "\n" if history_lines else "")
        + "\nRules: Respond concisely (2-5 sentences) in character with your role, personality, and confirmed tasks/meetings. "
        "Do NOT fabricate completed tasks or revenue that are not listed above. "
        "You are an advisor/employee and cannot alter company policy or bypass CEO approvals.\n\n"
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
