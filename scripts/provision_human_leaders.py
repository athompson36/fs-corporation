"""Idempotently provision the 3 human company leaders in an FS-Corporation SQLite database.

Creates (or updates in-place without deleting existing staff):
- Andrew — CEO (Executive department head)
- Jeff — Director of User Experience and Design (Art and Design department head)
- Branden — CFO (Finance department head)

Usage:
    python scripts/provision_human_leaders.py --db /path/to/company.db
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from company.core import Company

HUMAN_LEADERS = (
    {
        "employee_id": "human-andrew",
        "display_name": "Andrew",
        "department_id": "executive",
        "title": "CEO",
        "headline": "CEO & Founder (Human)",
        "background": "Human CEO and founder guiding FS-Corporation strategy, governance, and executive approvals. Attributes ready to customize.",
        "seniority": "executive",
        "assign_as_head": True,
        "update_department_head_title": False,
        "sprite": {
            "sprite_set": "executive",
            "body": "tailored",
            "palette": "cosmic",
            "accessories": {"badge": "executive"},
        },
    },
    {
        "employee_id": "human-jeff",
        "display_name": "Jeff",
        "department_id": "art",
        "title": "Director of User Experience and Design",
        "headline": "Director of User Experience and Design (Human)",
        "background": "Human Director of User Experience and Design leading product ergonomics, visual craft, and design systems. Attributes ready to customize.",
        "seniority": "executive",
        "assign_as_head": True,
        "update_department_head_title": True,
        "sprite": {
            "sprite_set": "creative",
            "body": "smock",
            "palette": "ultraviolet",
            "accessories": {"badge": "lead"},
        },
    },
    {
        "employee_id": "human-branden",
        "display_name": "Branden",
        "department_id": "finance",
        "title": "CFO",
        "headline": "Chief Financial Officer (Human)",
        "background": "Human CFO overseeing financial planning, integer-cent budgets, cost controls, and sustainability. Attributes ready to customize.",
        "seniority": "executive",
        "assign_as_head": True,
        "update_department_head_title": False,
        "sprite": {
            "sprite_set": "executive",
            "body": "tailored",
            "palette": "amber",
            "accessories": {"badge": "executive"},
        },
    },
)


def provision_human_leaders(company: Company, actor: str | None = None) -> list[dict]:
    who = actor or company.ceo
    company.seed_sprite_sets()
    results = []
    for spec in HUMAN_LEADERS:
        out = company.ensure_human_employee(who, **spec)
        results.append({
            "employee_id": out["employee"]["id"],
            "display_name": out["employee"]["display_name"],
            "position_id": out["employee"]["position_id"],
            "employee_type": out["employee"]["employee_type"],
            "is_human": out["employee"]["is_human"],
            "created": out["created"],
        })
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision Andrew (CEO), Jeff (Director of UX & Design), and Branden (CFO).")
    parser.add_argument("--db", required=True, help="Path to FS-Corporation SQLite database")
    parser.add_argument("--actor", default="human-ceo", help="Acting CEO/owner principal ID")
    args = parser.parse_args()

    comp = Company(args.db)
    try:
        results = provision_human_leaders(comp, actor=args.actor)
        print(json.dumps({"ok": True, "leaders": results}, indent=2))
    finally:
        comp.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
