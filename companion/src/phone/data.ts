import { useCallback, useEffect, useRef, useState } from "react";
import type {
  ActivityItem, ApiClient, DecisionItem, HeadquartersResponse, OrgDepartment, OwnerRequest, PromotionItem, WorkOrderMeasurementItem,
} from "../api/client";
import type { IconName, Someone } from "./ui";
import { cap, plural, title, usd, words } from "./words";

// The API returns these as open JSON objects; each field is read defensively below.
export type Any = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

/** What App already loads for every screen. */
export type Base = {
  dashboard: Any | null;
  projects: Any[];
  decisions: DecisionItem[];
  inbox: OwnerRequest[];
  organization: OrgDepartment[];
  promotions: PromotionItem[];
  activity: ActivityItem[];
  headquarters: HeadquartersResponse | null;
  measurements: WorkOrderMeasurementItem[];
};

const PATHS: Record<string, string> = {
  gov: "governance", people: "hr/development", finance: "finance/summary", consultant: "consultant-proposals",
  profiles: "model-profiles", usage: "model-usage?limit=30", bills: "finance/provider-invoices", periods: "finance/budget-periods",
  adjustments: "finance/adjustments", openings: "recruiting/openings", candidates: "recruiting/candidates",
  github: "github/status", push: "push/status", feeds: "feeds", workers: "workers/status", hosts: "worker-hosts",
  locks: "projects/locks", investments: "investments/overview",
};
const ALWAYS = ["people", "finance", "gov"];
const FOR: Record<string, string[]> = {
  today: ["consultant", "adjustments", "locks"], office: [], projects: ["locks"], people: ["openings", "candidates"],
  money: ["profiles", "usage", "bills", "periods", "adjustments", "investments"],
  settings: ["profiles", "github", "push", "feeds", "workers", "hosts"],
};
const FRESH = 30_000;

/** Extra data for one screen. Each part loads on its own so one failure never blanks the page. */
export function useScreenData(api: ApiClient, place: string, base: Base) {
  const [d, setD] = useState<Record<string, Any>>({});
  const [failed, setFailed] = useState<Record<string, boolean>>({});
  const got = useRef<Record<string, number>>({});
  const baseRef = useRef(base);
  baseRef.current = base;

  const load = useCallback(async (force = false) => {
    const now = Date.now();
    const one = async (key: string, path: string) => {
      if (!force && now - (got.current[key] || 0) < FRESH) return undefined;
      got.current[key] = now;
      try {
        const v = await api.get<Any>(`/api/v1/${path}`);
        setD((p) => ({ ...p, [key]: v }));
        setFailed((p) => (p[key] ? { ...p, [key]: false } : p));
        return v;
      } catch {
        got.current[key] = 0;
        setFailed((p) => ({ ...p, [key]: true }));
        return undefined;
      }
    };
    const enc = encodeURIComponent;
    const jobs = [...ALWAYS, ...(FOR[place] || [])].filter((k) => k !== "finance").map((k) => one(k, PATHS[k]));
    jobs.push(one("finance", PATHS.finance).then((f) => {
      const p = f?.open_budget_period;
      return p ? one("month", `scorecard?period_start=${enc(p.period_start)}&period_end=${enc(p.period_end)}`) : undefined;
    }));
    if (place === "projects") baseRef.current.projects.slice(0, 24).forEach((p) => jobs.push(one(`project:${p.id}`, `projects/${enc(p.id)}`)));
    if (place === "today" || place === "people") {
      baseRef.current.promotions.slice(0, 12).forEach((p) => jobs.push(one(`ladder:${p.employee_id}`, `employees/${enc(p.employee_id)}/ladder`)));
    }
    await Promise.all(jobs);
  }, [api, place]);

  // App refreshes its own data every 15 seconds; follow along, but only refetch what has gone stale.
  useEffect(() => { void load(); }, [load, base.dashboard]);
  return { d, failed, reload: () => load(true) };
}

export type Need = { key: string; to: string; icon?: IconName; tone?: "" | "w"; face?: Someone; t: string; s: string; project?: string };

export function makeView(base: Base, d: Record<string, Any>) {
  const depts = base.organization;
  const deptName = (id: unknown) => depts.find((x) => x.id === id)?.name || words(id);
  const staff = ((d.people?.employees || []) as Any[]).filter((e) => e.status !== "retired" && e.status !== "inactive");
  const person = (id: string): Someone & Any => staff.find((x) => x.id === id) as (Someone & Any) || { id, display_name: words(id) };
  const deptOf = (p: Any) => String(p.position_id || "").split(":")[0];
  const jobOf = (p: Any) => String(p.position_id || "").split(":")[1] || p.headline || "No job set";
  const who = (id: string) => {
    if (id === "ceo" || id === "owner") return "You";
    const p = staff.find((x) => x.id === id);
    return p ? String(p.display_name) : deptName(String(id || "").split(":")[0]);
  };
  const policy = (d.gov?.policy || d.gov?.current_policy || {}) as Any;
  const proposal = (id: string) => ((d.gov?.proposals || []) as Any[]).find((x) => x.id === id);
  const level = (emp: string, id: string) => {
    const l = ((d[`ladder:${emp}`]?.levels || []) as Any[]).find((x) => x.id === id);
    return l ? `level ${l.level_index}` : words(id).toLowerCase().replace(/^l(\d+)$/, "level $1");
  };
  const step = (p: PromotionItem) => `${cap(level(p.employee_id, p.from_level))} to ${level(p.employee_id, p.to_level)}`;

  /** The suggestion behind a measured change, by its own title when the server still has it. */
  const changeName = (m: WorkOrderMeasurementItem) => {
    const p = ((d.consultant?.proposals || d.consultant?.items || []) as Any[]).find((x) => x.id === m.proposal_id);
    return String(p?.body?.title || p?.title || words(m.proposal_id || m.work_order_id));
  };

  const needs: Need[] = [
    ...base.inbox.map((x): Need => ({
      key: `q${x.id}`, to: `today/question/${x.id}`, icon: "q", tone: "w", s: x.subject, project: (x as Any).project_id,
      t: `${deptName(x.department_id)} ${x.kind === "feedback" ? "has feedback for you" : x.kind === "escalation" ? "needs your help" : "has a question"}`,
    })),
    ...base.decisions.map((x): Need => {
      if (x.kind === "policy") {
        const p = proposal(x.id);
        const c = p ? changes(policy, p.body, who) : [];
        return { key: `p${x.id}`, to: `today/rule/${x.id}`, icon: "doc", t: `${p ? who(p.author) : "Someone"} wants a rule changed`,
          s: c.length === 1 && c[0].per ? `${c[0].to} a task, up from ${c[0].from}`.replace("up from", c[0].up ? "up from" : "down from") : x.summary || x.title };
      }
      if (x.kind === "consultant") return { key: `c${x.id}`, to: `today/idea/${x.id}`, icon: "idea", t: "A suggestion", s: x.title };
      if (x.kind === "expansion") return { key: `x${x.id}`, to: `today/room/${x.id}`, icon: "room", t: "A new room", s: x.title };
      if (x.kind === "project_kickoff") return { key: `k${x.id}`, to: `today/kickoff/${x.id}`, icon: "idea", tone: "", t: x.title || "Project kickoff", s: x.summary || "Approve plan and start work" };
      return { key: `o${x.id}`, to: `today/other/${x.id}`, icon: "doc", t: x.title, s: x.summary };
    }),
    ...base.promotions.map((x): Need => {
      const p = person(x.employee_id);
      return { key: `u${x.id}`, to: `today/promotion/${x.id}`, face: p, t: `Promote ${p.display_name}`, s: step(x) };
    }),
    ...base.measurements.filter((m) => m.baseline && !m.after).map((m): Need => ({
      key: `m${m.work_order_id}`, to: `today/outcome/${m.work_order_id}`, icon: "flag", t: "Did this work out?", s: changeName(m),
    })),
  ];

  const learning = (id: string) => ((d.people?.assignments || []) as Any[])
    .filter((l) => (l.learner || l.employee_id || l.assignee) === id && l.status !== "certified");
  const mood = (p: Any): [string, string] => {
    if (base.activity.some((a) => (a.participants || []).includes(p.id))) return ["Working", "a"];
    return learning(p.id).length ? ["Training due", "w"] : ["Free", ""];
  };

  const progress = (p: Any) => {
    const x = d[`project:${p.id}`];
    if (!x) return null;
    const tasks = (x.tasks || []) as Any[];
    const waiting = ((x.dispatches || []) as Any[]).filter((y) => y.status !== "assigned");
    const queuedInTasks = tasks.filter((t) => t.status === "queued").length;
    const extraQueued = Math.max(0, (p.open_queue_count || 0) - queuedInTasks);
    return { done: tasks.filter((t) => t.status === "accepted").length, all: tasks.length + waiting.length + extraQueued };
  };
  const paused = Boolean(base.dashboard?.company?.paused);
  const standing = (p: Any): [string, string] => {
    if (needs.some((n) => n.project === p.id)) return ["Waiting on you", "w"];
    if (p.completed) return ["Finished", "a"];
    if (Number(p.blocker_count || 0) > 0) return [`${p.blocker_count} locked`, "w"];
    const b = (p.blockers || []) as string[];
    if (paused || b.includes("company_paused")) return ["Paused", ""];
    if (b.includes("qc_pending")) return ["Being checked", "a"];
    if (b.includes("skill_gaps")) return ["Learning first", "w"];
    return p.open_queue_count || (p.departments || []).length || progress(p)?.all ? ["Working", "a"] : ["Not started", ""];
  };

  const f = d.finance;
  const period = f?.open_budget_period as Any | undefined;
  const gross = d.month?.metrics?.billed_cost_cents as number | undefined;
  const credits = d.adjustments
    ? ((d.adjustments.adjustments || []) as Any[]).filter((a) => period && (!a.created_at || (a.created_at >= period.period_start && a.created_at < period.period_end)))
      .reduce((n, a) => n + Number(a.amount_cents || 0), 0)
    : Number(f?.billed_adjustment_cents || 0);
  const cents = !f ? null : period ? (gross == null ? null : Math.max(0, gross - credits)) : Number(f.billed_cost_cents);
  const limit = period ? Number(period.limit_cents) : null;
  const span = period ? (Date.parse(period.period_end) - Date.parse(period.period_start)) / 864e5 : 0;
  const money = {
    cents, limit, period, pct: cents != null && limit ? Math.round((cents / limit) * 100) : null,
    days: period ? Math.max(0, Math.ceil((Date.parse(period.period_end) - Date.now()) / 864e5)) : 0,
    label: !period ? "Spent so far" : span > 26 && span < 33 ? "Spent this month" : "Spent in this budget",
    name: period && span > 26 && span < 33 ? new Date(Date.parse(period.period_start) + 5 * 864e5).toLocaleDateString("en-US", { month: "long" }) : "this budget",
  };

  const doing = (a: ActivityItem) => {
    const on = (a as Any).project_id ? ` on ${title((a as Any).project_id)}` : "";
    return ({ review: `Checking work${on}`, meeting: "In a meeting", cross_department: "Working with another department", context_request: "Asking for more detail" } as Record<string, string>)[a.kind] || `Working${on}`;
  };
  return { depts, deptName, staff, person, deptOf, jobOf, who, policy, proposal, step, needs, changeName, mood, learning, progress, standing, paused, money, doing };
}
export type View = ReturnType<typeof makeView>;

export type Change = { who: string; label: string; from: string; to: string; per?: boolean; up?: boolean };
/** Every difference between two rule sets, so nothing in a change is hidden from the owner. */
export function changes(from: Any | undefined, to: Any | undefined, who: (id: string) => string): Change[] {
  const out: Change[] = [];
  if (from && to && to.company_budget_cents !== undefined && from.company_budget_cents !== to.company_budget_cents) {
    out.push({ who: "The whole company", label: "Practice budget", from: usd(from.company_budget_cents, true), to: usd(to.company_budget_cents, true) });
  }
  const a = (from?.grants || {}) as Any;
  const b = (to?.grants || {}) as Any;
  new Set([...Object.keys(a), ...Object.keys(b)]).forEach((k) => {
    const x = a[k]; const y = b[k];
    if (!x) { out.push({ who: who(k), label: "May work without asking", from: "No", to: `Yes, up to ${usd(y.per_action_cents, true)} a task` }); return; }
    if (!y) { out.push({ who: who(k), label: "May work without asking", from: "Yes", to: "No" }); return; }
    if (x.per_action_cents !== y.per_action_cents) out.push({ who: who(k), label: "A task, without asking you", from: usd(x.per_action_cents, true), to: usd(y.per_action_cents, true), per: true, up: y.per_action_cents > x.per_action_cents });
    if (x.budget_cents !== y.budget_cents) out.push({ who: who(k), label: "In all", from: usd(x.budget_cents, true), to: usd(y.budget_cents, true) });
    ([["actions", "What they can do"], ["projects", "Which projects"], ["requires_approval", "Still asks you before"]] as const).forEach(([key, label]) => {
      const p = (x[key] || []).map(words).join(", ") || "Nothing"; const q = (y[key] || []).map(words).join(", ") || "Nothing";
      if (p !== q) out.push({ who: who(k), label, from: p, to: q });
    });
    if (x.expires_at !== y.expires_at) out.push({ who: who(k), label: "Lasts until", from: String(x.expires_at || "No end").slice(0, 10), to: String(y.expires_at || "No end").slice(0, 10) });
  });
  return out;
}

const BRAND: Record<string, string> = { anthropic: "Claude", openai: "GPT", gemini: "Gemini", google: "Gemini", ollama: "On your computer", mock: "Practice AI" };
export const isLocal = (p: Any) => /^https?:\/\/(127\.|localhost|\[::1\])/.test(p.body?.base_url || "") || ["ollama", "mock"].includes(p.body?.provider);
export const aiName = (p: Any) => String(p.body?.label || "").split(/\s*[,—–]\s*/)[0] || BRAND[p.body?.provider] || words(p.id);
export const aiWorks = (p: Any) => Boolean(p.enabled && (isLocal(p) || p.credential_configured));
export const centsOff = (c: number) => (Math.abs(c) < 100 ? plural(Math.abs(c), "cent") : usd(Math.abs(c)));
