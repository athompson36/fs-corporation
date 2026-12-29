import { useState, type FormEvent, type ReactNode } from "react";
import type { ApiClient, SessionInfo, SpriteSetSpec, WorkerCard } from "../api/client";
import { canAssignModels, canEnroll, canEscalate, canManageOrganization, canPause, canRespondInbox, canResume, hasScope } from "../scopes";
import type { CompanionTab } from "../urlState";
import { HqWorldView } from "../world/HqWorldView";
import { aiName, aiWorks, centsOff, changes, isLocal, type Any, type Base, type View } from "./data";
import { Btn, Card, Face, Ico, Icon, Kv, List, Meter, Pill, Row, type Ask, type IconName } from "./ui";
import { clock, day, plural, slug, title, usd, words } from "./words";

export type PageProps = {
  api: ApiClient;
  base: Base;
  v: View;
  d: Record<string, Any>;
  failed: Record<string, boolean>;
  scopes: string[] | undefined;
  spriteSets: SpriteSetSpec[];
  session: SessionInfo | null;
  version: string | null;
  pushStatus: string | null;
  pushOn: boolean;
  busy: boolean;
  go: (path: string) => void;
  /** Open one of the detailed panels. */
  open: (tab: CompanionTab, opts?: { mode?: "browse" | "manage"; group?: string; project?: string; worker?: string; section?: string }) => void;
  ask: (a: Ask) => void;
  run: (done: string, fn: () => Promise<unknown>, then?: string) => Promise<boolean>;
  onMutated: () => Promise<void>;
  onEnablePush: () => Promise<void>;
  onTestPush: () => Promise<void>;
  onDisconnect: () => Promise<void>;
};

const enc = encodeURIComponent;

export const Head = ({ t, s, go }: { t: ReactNode; s?: ReactNode; go: (p: string) => void }) => (
  <header className="ph-hd"><div><h1>{t}</h1>{s ? <p className="m s">{s}</p> : null}</div>
    <button type="button" className="gear" aria-label="Settings" onClick={() => go("settings")}><Icon n="settings" /></button></header>
);
export const Back = ({ to, label, go }: { to: string; label: string; go: (p: string) => void }) => (
  <button type="button" className="bk" onClick={() => go(to)}><Icon n="back" size={20} />{label}</button>
);
const Note = ({ children }: { children: ReactNode }) => <p className="m s note">{children}</p>;
const cannot = "This phone can look but not change this.";

// ------------------------------------------------------------------ Today
export function Today({ v, base, scopes, go, run, api, failed }: PageProps) {
  const n = v.needs.length;
  const turned = base.measurements.filter((m) => m.deltas);
  const m = v.money;
  return (
    <>
      <Head go={go} t={n ? `${plural(n, "thing")} ${n === 1 ? "needs" : "need"} your OK` : "Nothing needs you"}
        s={v.paused ? "The company is paused." : n ? "Nothing here happens until you say so." : "Work carries on without you."} />
      {v.paused ? <Btn tone="pri lg" disabled={!canResume(scopes)} onClick={() => void run("The company is open again.", () => api.resume())}>Open the company again</Btn> : null}
      {n ? <List>{v.needs.map((x) => (
        <Row key={x.key} lead={x.face ? <Face p={x.face} /> : <Ico n={x.icon || "doc"} tone={x.tone} />} t={x.t} s={x.s} onClick={() => go(x.to)} />
      ))}</List> : <Card><b>You’re all caught up</b><p className="m s">Questions and approvals show up here.</p></Card>}
      <button type="button" className="crd" onClick={() => go("money")}>
        <span className="sb"><span><span className="m s">{m.label}</span><span className="big28">{failed.finance ? "Not available" : usd(m.cents)}</span></span>
          <span className="m s">{m.limit != null ? `of ${usd(m.limit, true)}` : "No limit set"}</span></span>
        {m.pct != null ? <Meter pct={m.pct} /> : null}
      </button>
      {turned.length ? <><h2>How changes turned out</h2><List>{turned.map((x) => (
        <Row key={x.work_order_id} lead={<Ico n="flag" tone="a" />} t={v.changeName(x)}
          s={Object.entries(x.deltas || {}).map(([k, c]) => `${words(k)} ${c > 0 ? "up" : c < 0 ? "down" : "unchanged"}${c ? ` ${Math.abs(c)}` : ""}`).join(". ")} />
      ))}</List></> : null}
      {canEscalate(scopes) ? <Btn icon="plus" onClick={() => go("today/note")}>Write a note to yourself</Btn> : null}
    </>
  );
}

const Foot = ({ children }: { children: ReactNode }) => <div className="foot">{children}</div>;

export function TodayItem(props: PageProps & { kind: string; id: string }) {
  const { v, base, d, scopes, go, ask, run, api, busy, kind, id } = props;
  const [text, setText] = useState("");
  const back = <Back to="today" label="Today" go={go} />;
  const gone = <>{back}<h1>That’s been taken care of</h1><p className="m">It isn’t waiting for you any more.</p><Btn tone="pri lg" onClick={() => go("today")}>Back to Today</Btn></>;

  if (kind === "note") return <NoteForm {...props} />;
  if (kind === "question") {
    const q = base.inbox.find((x) => x.id === id);
    if (!q) return gone;
    const by = v.deptName(q.department_id);
    return (
      <>{back}<h1>{q.subject}</h1><p className="m">{by} asked.</p>
        <Card><p className="say">{q.body}</p></Card>
        <form className="stack" onSubmit={(e) => { e.preventDefault(); void run("Your answer is on its way.", () => api.respondOwner(q.id, text.trim()), "today"); }}>
          <label>Your answer<textarea required rows={5} value={text} onChange={(e) => setText(e.target.value)} /></label>
          <Btn tone="pri lg" submit disabled={busy || !text.trim() || !canRespondInbox(scopes)}>Send the answer</Btn>
          {canRespondInbox(scopes) ? null : <Note>{cannot}</Note>}
        </form></>
    );
  }
  if (kind === "rule") {
    const item = base.decisions.find((x) => x.id === id && x.kind === "policy");
    if (!item) return gone;
    const p = v.proposal(id);
    const list = p ? changes(v.policy, p.body, v.who) : [];
    const one = list.length === 1 && list[0].per ? list[0] : null;
    const ok = hasScope(scopes, "policy.approve");
    return (
      <>{back}<h1>{p ? v.who(p.author) : "Someone"} wants a rule changed</h1><p className="m">{p?.reason ? `“${p.reason}”` : item.summary}</p>
        {one ? <div className="pairc"><Card><span className="m s">Today</span><span className="big">{one.from}</span><span className="m s">a task</span></Card>
          <Card className="new"><span className="m s">If you approve</span><span className="big a">{one.to}</span><span className="m s">a task</span></Card></div>
          : list.map((c, i) => <Card key={i}><b>{c.who}</b><p className="m s">{c.label}</p><p>{c.from} to <b className="a">{c.to}</b></p></Card>)}
        {!p ? <Card><p>The details didn’t load, so you can’t approve this here yet. Try again in a moment.</p></Card> : null}
        <Card>{one ? <Kv k={`Anything over ${one.to}`}>Still asks you</Kv> : null}<Kv k="Undo it later">Yes, any time</Kv></Card>
        <Foot><Btn tone="pri lg" disabled={busy || !ok || !p} onClick={() => void run("The rule has changed.", () => api.policyDecision(id, "approved", "Approved by the owner"), "today")}>Approve the change</Btn>
          <Btn tone="lg" disabled={busy || !ok} onClick={() => ask({ title: "Say no to this change?", text: "A short reason helps them ask better next time.", yes: "Say no", reason: true, run: (r) => run("Turned down.", () => api.policyDecision(id, "rejected", r), "today") })}>Say no</Btn>
          {ok ? null : <Note>{cannot}</Note>}</Foot></>
    );
  }
  if (kind === "idea") {
    const item = base.decisions.find((x) => x.id === id && x.kind === "consultant");
    if (!item) return gone;
    const b = (((d.consultant?.proposals || d.consultant?.items || []) as Any[]).find((x) => x.id === id)?.body || {}) as Any;
    const ok = hasScope(scopes, "consultant.decide");
    return (
      <>{back}<h1>{b.title || item.title}</h1><p className="m">From your consultant. It’s advice until you approve it.</p>
        {b.finding ? <Card><h2>What they noticed</h2><p className="say">{b.finding}</p></Card> : null}
        <Card><h2>What they suggest</h2><p className="say">{b.recommendation || item.summary}</p></Card>
        <Foot><Btn tone="pri lg" disabled={busy || !ok} onClick={() => void run("Approved.", () => api.consultantDecision(id, "approved", "approved by the owner"), "today")}>Approve the suggestion</Btn>
          <Btn tone="lg" disabled={busy || !ok} onClick={() => ask({ title: "Say no to this suggestion?", text: "Your consultant learns from the reason.", yes: "Say no", reason: true, run: (r) => run("Turned down.", () => api.consultantDecision(id, "rejected", r), "today") })}>Say no</Btn>
          {ok ? null : <Note>{cannot}</Note>}</Foot></>
    );
  }
  if (kind === "room") {
    const item = base.decisions.find((x) => x.id === id && x.kind === "expansion");
    if (!item) return gone;
    const ok = hasScope(scopes, "facilities.approve");
    return (
      <>{back}<h1>A new room for {item.project_id ? title(item.project_id) : "finished work"}</h1><p className="m">Finished projects can earn the company more space.</p>
        <Card><p>{item.title}</p><Kv k="Cost worked out">{item.summary === "costed" ? "Yes" : "Not yet"}</Kv></Card>
        <Foot><Btn tone="pri lg" disabled={busy || !ok} onClick={() => void run("The room is approved.", () => api.approveExpansion(id), "today")}>Approve the room</Btn>
          <Btn tone="lg" onClick={() => go("today")}>Not now</Btn>
          {ok ? null : <Note>New rooms are approved on the computer.</Note>}</Foot></>
    );
  }
  if (kind === "promotion") {
    const x = base.promotions.find((y) => y.id === id);
    if (!x) return gone;
    const p = v.person(x.employee_id);
    const ok = canManageOrganization(scopes);
    return (
      <>{back}<h1>Promote {p.display_name}?</h1><p className="m">{v.step(x)}.</p>
        <Card><div className="fl"><Face p={p} size={72} /><div><b>{p.display_name}</b><p className="m s">{p.position_id ? `${v.jobOf(p)}, ${v.deptName(v.deptOf(p))}` : ""}</p></div></div></Card>
        <Btn onClick={() => go(`people/${enc(p.id)}`)}>See their page</Btn>
        <Foot><Btn tone="pri lg" disabled={busy || !ok} onClick={() => void run("Promoted.", () => api.decidePromotion(id, "approved"), "today")}>Promote</Btn>
          <Btn tone="lg" disabled={busy || !ok} onClick={() => void run("Not this time.", () => api.decidePromotion(id, "rejected"), "today")}>Not yet</Btn>
          {ok ? null : <Note>{cannot}</Note>}</Foot></>
    );
  }
  if (kind === "outcome") {
    const x = base.measurements.find((y) => y.work_order_id === id && !y.after);
    if (!x) return gone;
    return (
      <>{back}<h1>Did this work out?</h1><p className="m">{v.changeName(x)}</p>
        <Card><h2>Before the change</h2>{Object.entries(x.baseline?.metrics || {}).map(([k, n]) => <Kv key={k} k={words(k)} num>{n}</Kv>)}</Card>
        <Foot><Btn tone="pri lg" disabled={busy || !canPause(scopes)} onClick={() => void run("Measured again.", () => api.completeWorkOrderOutcome(id, { status: "done" }), "today")}>Mark it done and measure again</Btn></Foot></>
    );
  }
  if (kind === "kickoff") {
    const item = base.decisions.find((x) => x.id === id && x.kind === "project_kickoff") as Any | undefined;
    if (!item) return gone;
    const plan = (item.plan || {}) as Any;
    const ok = canEnroll(scopes);
    return (
      <>{back}<h1>{item.title || "Project kickoff"}</h1><p className="m">{item.summary || "From a Boardroom brainstorming meeting."}</p>
        {plan.brief ? <Card><h2>Plan</h2><p className="say">{String(plan.brief)}</p></Card> : null}
        <Card>{item.project_id ? <Kv k="Project">{title(item.project_id)}</Kv> : null}<Kv k="Budget" num>{usd(item.total_budget_cents || 0)}</Kv></Card>
        <Foot><Btn tone="pri lg" disabled={busy || !ok} onClick={() => void run("Project approved and started.", () => api.decideMeetingKickoff(id, "approved", "Approved from phone", plan), "today")}>Approve & start project</Btn>
          <Btn tone="lg" disabled={busy || !ok} onClick={() => ask({ title: "Dismiss this plan?", text: "Nothing starts and the transcript stays in Boardroom.", yes: "Dismiss", reason: true, run: (r) => run("Dismissed.", () => api.decideMeetingKickoff(id, "rejected", r), "today") })}>Dismiss</Btn>
          {ok ? null : <Note>{cannot}</Note>}</Foot></>
    );
  }
  const other = base.decisions.find((x) => x.id === id);
  return other ? <>{back}<h1>{other.title}</h1><Card><p className="say">{other.summary}</p></Card><Note>Decide this one on the computer.</Note></> : gone;
}

function NoteForm({ v, api, go, run, busy }: PageProps) {
  const [f, set] = useState({ dept: v.depts[0]?.id || "", subject: "", body: "" });
  const send = (e: FormEvent) => {
    e.preventDefault();
    void run("Added to Today.", () => api.escalateOwner(f.dept, "escalation", f.subject.trim(), f.body.trim()), "today");
  };
  return (
    <><Back to="today" label="Today" go={go} /><h1>Write a note to yourself</h1><p className="m">It waits on Today until you answer it.</p>
      <form className="stack" onSubmit={send}>
        <label>About which department?<select value={f.dept} onChange={(e) => set({ ...f, dept: e.target.value })}>{v.depts.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
        <label>What’s it about?<input required value={f.subject} onChange={(e) => set({ ...f, subject: e.target.value })} /></label>
        <label>Details<textarea required rows={4} value={f.body} onChange={(e) => set({ ...f, body: e.target.value })} /></label>
        <Btn tone="pri lg" submit disabled={busy || !f.dept}>Save the note</Btn>
      </form></>
  );
}

// ------------------------------------------------------------------ Office
export function Office({ v, base, api, spriteSets, scopes, go, onMutated, run, busy: saving }: PageProps) {
  const asking = new Set(base.inbox.map((x) => x.department_id));
  const busy = new Set(base.activity.map((a) => a.department_id).filter((x) => x && !asking.has(x))).size;
  const rooms = base.headquarters?.rooms?.length || 0;
  const [hideNow, setHideNow] = useState<boolean>(() => {
    try { return localStorage.getItem("fs_phone_now_hidden") === "1"; } catch { return false; }
  });
  const toggleNow = () => {
    const next = !hideNow;
    setHideNow(next);
    try { localStorage.setItem("fs_phone_now_hidden", next ? "1" : "0"); } catch { /* ignore */ }
  };
  return (
    <><Head go={go} t={!rooms ? "There’s no office yet" : busy ? `${plural(busy, "department")} ${busy === 1 ? "is" : "are"} working` : "The office is quiet"}
      s={rooms ? "Tap a room to see who’s there." : "Open one with a room for each department."} />
      {base.activity.length ? (
        hideNow
          ? <Btn onClick={toggleNow}>{`Show Right now (${base.activity.length})`}</Btn>
          : <Card><div className="sb"><h2>Right now</h2><button type="button" className="bk" onClick={toggleNow}>Hide</button></div>{base.activity.slice(0, 4).map((a) => (
            <Row key={a.id} lead={<Ico n={a.kind === "review" ? "check" : "office"} tone="a" />} t={v.deptName(a.department_id)} s={asking.has(a.department_id as string) ? "Waiting on you" : v.doing(a)} />
          ))}</Card>
      ) : null}
      {rooms ? null : <Btn tone="pri lg" disabled={saving || !canManageOrganization(scopes)} onClick={() => void run("The office is open.", () => api.createDefaultFloorplan())}>Open the office</Btn>}
      {rooms ? <div className="world"><HqWorldView api={api} headquarters={base.headquarters} activity={base.activity} spriteSets={spriteSets}
        canManage={canManageOrganization(scopes)} onMutated={onMutated} /></div> : null}</>
  );
}

// ------------------------------------------------------------------ Projects
const projectIcon = (p: Any): IconName => (/esp|pump|board|sensor|hardware|firmware/i.test(`${p.id} ${p.brief || ""} ${p.platform || ""} ${p.domain || ""}`) ? "chip"
  : /phone|mobile|\bapp\b/i.test(`${p.brief || ""}`) ? "phone" : /web|site/i.test(`${p.brief || ""}`) ? "web" : "projects");

export function Projects({ v, base, scopes, go, open }: PageProps) {
  const ps = base.projects;
  const waiting = ps.filter((p) => v.standing(p)[1] === "w").length;
  return (
    <><Head go={go} t={ps.length ? plural(ps.length, "project") : "No projects yet"}
      s={!ps.length ? "Say what you want and the company gets to work." : waiting ? `${waiting === 1 ? "One is" : `${waiting} are`} waiting on you.` : "Nothing is waiting on you."} />
      {ps.map((p) => {
        const g = v.progress(p); const [t, tone] = v.standing(p);
        return (
          <button type="button" className="crd" key={p.id} onClick={() => go(`projects/${enc(p.id)}`)}>
            <span className="fl"><Ico n={projectIcon(p)} /><b className="t">{title(p.id)}</b><Pill tone={tone}>{t}</Pill></span>
            {g ? <span className="fl prg"><span className="t"><Meter pct={g.all ? (g.done / g.all) * 100 : 0} /></span><span className="m s">{g.all ? `${g.done} of ${g.all}` : "No tasks yet"}</span></span> : null}
          </button>
        );
      })}
      <Btn tone="pri lg" icon="plus" disabled={!canEnroll(scopes)} onClick={() => go("projects/new")}>New project</Btn>
      <List><Row lead={<Ico n="flag" />} t="Goals and scorecard" s="What you’re aiming for" onClick={() => open("corporate")} />
        <Row lead={<Ico n="box" />} t="Bring in a project" s="From a folder or GitHub" onClick={() => open("projects", { mode: "manage", group: "github" })} /></List></>
  );
}

const TASK: Record<string, [string, string]> = {
  queued: ["Not started", ""], leased: ["Working", "a"], running: ["Working", "a"], produced: ["Ready to check", "w"], accepted: ["Finished", "a"],
  cancelled: ["Stopped", ""], failed: ["Failed", "w"], assigned: ["Handed out", "a"], review: ["Being checked", "a"],
  queued_for_head: ["Waiting for the head", ""], blocked_vacant_head: ["Nobody in charge", "w"],
};
export function Project({ v, base, d, scopes, go, open, api, run, busy, id }: PageProps & { id: string }) {
  const p = base.projects.find((x) => x.id === id);
  const back = <Back to="projects" label="Projects" go={go} />;
  const [prompt, setPrompt] = useState("Fulfill all locked items and finish queued work");
  if (!p) return <>{back}<h1>That project isn’t here</h1></>;
  const x = d[`project:${id}`] || {};
  const tasks = (x.tasks || []) as Any[]; const waiting = ((x.dispatches || []) as Any[]).filter((y) => y.status !== "assigned");
  const locks = (x.locks || []) as Any[];
  const g = v.progress(p); const [t, tone] = v.standing(p);
  return (
    <>{back}<div className="sb"><h1>{title(id)}</h1><Pill tone={tone}>{t}</Pill></div><p className="m">{p.brief || x.brief}</p>
      {g?.all ? <Card><div className="sb"><b>{g.done} of {g.all} finished</b></div><Meter pct={(g.done / g.all) * 100} /></Card> : null}
      {locks.length ? (
        <Card>
          <div className="sb"><h2>{plural(locks.length, "locked item")}</h2><Pill tone="w">Needs fix</Pill></div>
          {locks.map((l) => (
            <Row key={String(l.id)} t={String(l.title)} s={String(l.reason)}
              end={<Btn tone="ok" disabled={busy || !canEnroll(scopes)} onClick={() => void run("Fixed.", () => api.fixProjectLock(id, String(l.id), String(l.fix_action)))}>{String(l.fix_label || "Fix")}</Btn>} />
          ))}
          <form className="stack" onSubmit={(e) => { e.preventDefault(); void run("Fulfilled locked items.", () => api.fulfillJobPrompt(id, prompt)); }}>
            <label>Fulfill all by prompt<input value={prompt} onChange={(e) => setPrompt(e.target.value)} /></label>
            <Btn tone="pri lg" submit disabled={busy || !canEnroll(scopes)}>Run prompt &amp; unlock all</Btn>
          </form>
        </Card>
      ) : null}
      {v.needs.filter((n) => n.project === id).map((n) => <List key={n.key}><Row lead={<Ico n="q" tone="w" />} t={n.t} s={n.s} onClick={() => go(n.to)} /></List>)}
      <h2>Work</h2>
      {tasks.length || waiting.length ? <List>
        {waiting.map((w) => { const s = TASK[w.status] || [words(w.status), ""]; return <Row key={w.id} t={v.deptName(w.department_id)} s="Handed to the department" end={<Pill tone={s[1]}>{s[0]}</Pill>} />; })}
        {tasks.map((w) => { const s = TASK[w.status] || [words(w.status), ""]; const n = String(w.id || w.task_id || ""); return <Row key={n} t={/^dispatch-/.test(n) ? `Work for ${title(id)}` : words(n)} end={<Pill tone={s[1]}>{s[0]}</Pill>} />; })}
      </List> : <Card><p className="m">Nothing handed out yet.</p></Card>}
      <Btn tone="pri lg" disabled={!canEnroll(scopes)} onClick={() => open("projects", { project: id })}>Hand out work</Btn></>
  );
}

export function NewProject({ base, api, go, run, busy, open }: PageProps) {
  const [f, set] = useState({ name: "", brief: "" });
  const id = slug(f.name); const taken = base.projects.some((p) => p.id === id);
  return (
    <><Back to="projects" label="Projects" go={go} /><h1>New project</h1><p className="m">Say what you want. You hand out the work next.</p>
      <form className="stack" onSubmit={(e) => { e.preventDefault(); void run("Your project is ready.", () => api.enrollProject(id, f.brief.trim()), `projects/${id}`); }}>
        <label>Name<input required value={f.name} placeholder="Birdhouse camera" onChange={(e) => set({ ...f, name: e.target.value })} /></label>
        {taken ? <p className="w s">You already have a project with that name.</p> : null}
        <label>What do you want?<textarea required rows={5} value={f.brief} placeholder="A birdhouse camera that texts me" onChange={(e) => set({ ...f, brief: e.target.value })} /></label>
        <Btn tone="pri lg" submit disabled={busy || !id || taken || !f.brief.trim()}>Start the project</Btn>
      </form>
      <Btn onClick={() => open("projects", { mode: "manage", group: "github" })}>Bring one in from GitHub</Btn></>
  );
}

// ------------------------------------------------------------------ People
export function People({ v, d, api, scopes, failed, go, run, busy }: PageProps) {
  const due = v.staff.filter((p) => v.learning(p.id).length).length;
  const vacCount = Number(d.openings?.vacant_count || 0);
  return (
    <><Head go={go} t={failed.people ? "Staff aren’t available" : v.staff.length ? `${plural(v.staff.length, "person works", "people work")} here` : "Nobody works here yet"}
      s={due ? `${due === 1 ? "One has" : due === 2 ? "Two have" : `${due} have`} training that’s due.` : v.staff.length ? "Everyone’s training is up to date." : "Fill all open positions in one tap."} />
      {vacCount > 0 ? <Btn tone="pri lg" disabled={busy || !canManageOrganization(scopes)} onClick={() => void run("All open positions filled.", () => api.fillAllOpenPositions())}>{`Fill all ${vacCount} open positions`}</Btn> : null}
      {v.staff.length ? <List>{v.staff.map((p) => { const [t, tone] = v.mood(p); const isH = Boolean(p.is_human || p.employee_type === "human"); return (
        <Row key={p.id} lead={<Face p={v.person(p.id)} />} t={p.display_name} s={v.deptName(v.deptOf(p))} end={<span className="fl" style={{ gap: 6 }}>{isH ? <Pill tone="h">Human</Pill> : null}<Pill tone={tone}>{t}</Pill></span>} onClick={() => go(`people/${enc(p.id)}`)} />
      ); })}</List> : null}
      <div className="pairc"><Btn onClick={() => go("people/departments")}>Departments</Btn><Btn tone="ok" onClick={() => go("people/hire")}>Hire</Btn></div></>
  );
}

export function Person({ v, base, go, open, id, card }: PageProps & { id: string; card: WorkerCard | null }) {
  const p = v.person(id); const known = v.staff.some((x) => x.id === id); const [t, tone] = v.mood(p); const up = base.promotions.find((x) => x.employee_id === id);
  const isHuman = Boolean(card?.is_human || card?.employee_type === "human" || p?.is_human || p?.employee_type === "human");
  return (
    <><Back to="people" label="People" go={go} />
      <div className="fl"><Face p={p} size={84} /><div><h1>{p.display_name}</h1><p className="m">{known ? `${v.jobOf(p)}, ${v.deptName(v.deptOf(p))}` : "Not on the staff list"}</p></div></div>
      {known ? <div className="fl" style={{ gap: 8 }}>{isHuman ? <Pill tone="h">Human</Pill> : <Pill>AI</Pill>}<Pill tone={tone}>{t}</Pill></div> : null}
      {up ? <List><Row lead={<Ico n="up" tone="a" />} t="Up for a promotion" s={v.step(up)} onClick={() => go(`today/promotion/${up.id}`)} /></List> : null}
      {card?.identity ? <Card><h2>About {String(p.display_name).split(" ")[0]}</h2><p className="say">{card.identity.background}</p>
        <Kv k="Type">{isHuman ? "Human" : "AI"}</Kv>
        {card.seniority ? <Kv k="Experience">{words(card.seniority)}</Kv> : null}
        <Kv k="Good at">{[...[card.strengths || []].flat(), ...(card.skills || []).map((x) => x.name)].join(", ") || "Not written down"}</Kv>
        <Kv k="Jobs">{(card.position_assignments || []).map((x) => x.title).join(", ") || "None"}</Kv>
        {(card.responsibilities || []).length ? <Kv k="Responsibilities">{(card.responsibilities || []).slice(0, 3).join(" · ")}</Kv> : null}
        {card.sprite?.custom_image ? <Kv k="Sprite image">{`${card.sprite.custom_image.filename} (${card.sprite.custom_image.width}×${card.sprite.custom_image.height})`}</Kv> : null}
      </Card> : null}
      <Btn tone="ok" onClick={() => open("organization", { mode: "manage", group: "lookup", worker: id })}>Change their look or details</Btn></>
  );
}

export function Departments({ v, go, open }: PageProps) {
  const lead = v.depts.filter((x) => x.seat?.principal_id);
  const none = v.depts.length - lead.length;
  return (
    <><Back to="people" label="People" go={go} /><h1>{plural(v.depts.length, "department")}</h1><p className="m">{none ? `${none === 1 ? "One has" : `${none} have`} no one in charge.` : "Every one has someone in charge."}</p>
      <List>{v.depts.map((x) => <Row key={x.id} t={x.name} s={x.seat?.principal_id ? `Led by ${x.seat.title || words(String(x.seat.principal_id).split(":")[1] || v.who(x.seat.principal_id))}` : "No one in charge"}
        end={<Pill tone={x.seat?.principal_id ? "a" : "w"}>{x.seat?.principal_id && x.status === "active" ? "Open" : x.seat?.principal_id ? "Closed" : "Empty"}</Pill>} />)}</List>
      <Btn tone="ok" onClick={() => open("organization", { mode: "manage", group: "seats" })}>Change who’s in charge</Btn>
      <Btn onClick={() => open("organization")}>Jobs and departments, detailed</Btn></>
  );
}

export function Hire({ v, d, api, scopes, go, run, busy }: PageProps) {
  const o = d.openings || {}; const vac = (o.vacant_openings || []) as Any[]; const seen = new Set(vac.map((x) => x.position_id));
  const jobs = [...vac, ...((o.all_positions || []) as Any[]).filter((x) => !seen.has(x.position_id))];
  const people = ((d.candidates?.candidates || []) as Any[]).filter((c) => c.status === "draft" || c.status === "applicant");
  const ready = Boolean(o.api_connection?.connected && o.best_model); const ok = canManageOrganization(scopes);
  const [f, set] = useState({ job: "", focus: "", count: "3" });
  const [cwOpen, setCwOpen] = useState(false);
  const [cwMd, setCwMd] = useState("");
  const [cwSpriteB64, setCwSpriteB64] = useState<string | null>(null);
  const [cwSpriteName, setCwSpriteName] = useState<string | null>(null);
  const [cwPrev, setCwPrev] = useState<{ valid: boolean; errors: string[]; warnings: string[]; parsed?: Any; resolved?: Any } | null>(null);
  const find = (e: FormEvent) => {
    e.preventDefault();
    const [dept, pos] = f.job.split("||");
    void run("Here’s who we found.", () => api.findCandidates({ count: Number(f.count), focus_notes: f.focus.trim(), ...(dept ? { department_id: dept } : {}), ...(pos ? { position_id: pos } : {}) }));
  };
  const loadTemplate = async () => {
    try {
      const tpl = await api.workerBlueprintTemplate();
      setCwMd(tpl.markdown || "");
      const pr = await api.previewCustomWorker({
        markdown: tpl.markdown || "",
        ...(cwSpriteB64 ? { sprite_image_base64: cwSpriteB64, sprite_filename: cwSpriteName || "sprite.png" } : {}),
      });
      setCwPrev(pr);
    } catch { /* surfaced if user submits */ }
  };
  const validateBlueprint = async (mdText: string, spB64: string | null, spName: string | null) => {
    if (!mdText.trim()) return;
    try {
      const pr = await api.previewCustomWorker({
        markdown: mdText,
        ...(spB64 ? { sprite_image_base64: spB64, sprite_filename: spName || "sprite.png" } : {}),
      });
      setCwPrev(pr);
    } catch (err) {
      setCwPrev({ valid: false, errors: [err instanceof Error ? err.message : String(err)], warnings: [] });
    }
  };
  const submitCustomWorker = (e: FormEvent) => {
    e.preventDefault();
    void run("Custom worker hired.", async () => {
      await api.createCustomWorker({
        markdown: cwMd,
        ...(cwSpriteB64 ? { sprite_image_base64: cwSpriteB64, sprite_filename: cwSpriteName || "sprite.png" } : {}),
      });
      setCwOpen(false);
      setCwMd("");
      setCwSpriteB64(null);
      setCwSpriteName(null);
      setCwPrev(null);
    }, "people");
  };
  const job = (id: unknown) => String(id || "").split(":")[1] || words(id);
  const totalVac = Number(o.vacant_count || vac.length || 0);
  return (
    <><Back to="people" label="People" go={go} /><h1>{people.length ? `${plural(people.length, "person", "people")} to choose from` : "Find someone new"}</h1>
      <p className="m">{!ok ? cannot : totalVac ? `${plural(totalVac, "open position")} across departments — fill all at once or search individually.` : ready || people.length ? "Your AI writes the people you choose from." : "Connect an AI first. It writes the people you choose from."}</p>
      {totalVac > 0 ? <Btn tone="pri lg" disabled={busy || !ok} onClick={() => void run("All open positions filled.", () => api.fillAllOpenPositions())}>{`Fill all ${totalVac} open positions`}</Btn> : null}
      {people.map((c) => <Card key={c.id}><div className="fl"><Face p={{ id: c.id, display_name: c.display_name, sprite: c.sprite }} size={60} /><div className="t"><b>{c.display_name}</b><p className="m s">{job(c.target_position_id)}, {v.deptName(c.target_department_id)}</p></div></div>
        <p>{c.background || c.bio || c.headline}</p><div className="wrap">{((c.personality_traits || []) as string[]).slice(0, 3).map((x) => <Pill key={x}>{words(x)}</Pill>)}</div>
        <div className="pairc"><Btn tone="ok" disabled={busy || !ok} onClick={() => void run(`${c.display_name} is hired.`, () => api.hireCandidate(c.id))}>Hire {String(c.display_name).split(" ")[0]}</Btn>
          <Btn disabled={busy || !ok} onClick={() => void run("Passed.", () => api.passCandidate(c.id))}>Pass</Btn></div></Card>)}
      <form className="stack" onSubmit={find}>
        <label>Job to fill<select value={f.job} onChange={(e) => set({ ...f, job: e.target.value })}><option value="">Any empty job</option>{jobs.map((x) => <option key={x.position_id} value={`${x.department_id}||${x.position_id}`}>{x.title}, {x.department_name}</option>)}</select></label>
        <label>Anyone in mind? (optional)<input value={f.focus} placeholder="Patient, knows small electronics" onChange={(e) => set({ ...f, focus: e.target.value })} /></label>
        <label>How many<select value={f.count} onChange={(e) => set({ ...f, count: e.target.value })}>{[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{plural(n, "person", "people")}</option>)}</select></label>
        <Btn tone={people.length ? "ok lg" : "pri lg"} submit disabled={busy || !ready || !ok}>{busy ? "Looking" : people.length ? "Find more people" : "Find people"}</Btn>
      </form>
      <Card>
        <h2>Create from .md + sprite</h2>
        <p className="m s">Upload a Markdown worker blueprint (.md) and optional PNG, WebP, or JPEG sprite image.</p>
        {!cwOpen ? (
          <Btn tone="ok" disabled={!ok} onClick={() => { setCwOpen(true); if (!cwMd) void loadTemplate(); }}>Import custom worker</Btn>
        ) : (
          <form className="stack" onSubmit={submitCustomWorker}>
            <label>Blueprint (.md file)<input type="file" accept=".md,.markdown,text/markdown,text/plain" onChange={(e) => {
              const file = e.target.files?.[0];
              if (!file) return;
              const r = new FileReader();
              r.onload = () => { const t = String(r.result || ""); setCwMd(t); void validateBlueprint(t, cwSpriteB64, cwSpriteName); };
              r.readAsText(file);
            }} /></label>
            <label>Sprite image (optional PNG/WebP/JPEG)<input type="file" accept="image/png,image/webp,image/jpeg" onChange={(e) => {
              const file = e.target.files?.[0];
              if (!file) { setCwSpriteB64(null); setCwSpriteName(null); return; }
              setCwSpriteName(file.name);
              const r = new FileReader();
              r.onload = () => { const b = String(r.result || ""); setCwSpriteB64(b); void validateBlueprint(cwMd, b, file.name); };
              r.readAsDataURL(file);
            }} /></label>
            {cwSpriteB64 ? <div className="fl"><img src={cwSpriteB64} alt={cwSpriteName || "sprite"} style={{ width: 48, height: 48, objectFit: "contain", borderRadius: 8, background: "#0c1220" }} /><span className="m s">{cwSpriteName}</span></div> : null}
            <label>Markdown blueprint<textarea required rows={8} value={cwMd} onChange={(e) => setCwMd(e.target.value)} style={{ fontFamily: "ui-monospace, monospace", fontSize: 12 }} /></label>
            <div className="pairc">
              <Btn onClick={() => void validateBlueprint(cwMd, cwSpriteB64, cwSpriteName)}>Validate</Btn>
              <Btn onClick={() => void loadTemplate()}>Load example</Btn>
            </div>
            {cwPrev ? (
              <div className="stack">
                <Pill tone={cwPrev.valid ? "a" : "w"}>{cwPrev.valid ? `Ready: ${String(cwPrev.parsed?.display_name || "Worker")}` : `${cwPrev.errors.length} error(s)`}</Pill>
                {cwPrev.errors.map((err, i) => <p key={i} className="w s">{err}</p>)}
                {cwPrev.warnings.map((w, i) => <p key={i} className="m s">{w}</p>)}
              </div>
            ) : null}
            <div className="pairc">
              <Btn tone="pri" submit disabled={busy || !ok || !cwMd.trim()}>Create &amp; hire</Btn>
              <Btn onClick={() => setCwOpen(false)}>Cancel</Btn>
            </div>
          </form>
        )}
      </Card></>
  );
}

// ------------------------------------------------------------------ Money
export function Money({ v, d, failed, base, api, scopes, go, open, ask, run, busy }: PageProps) {
  const m = v.money; const profiles = (d.profiles?.profiles || []) as Any[]; const by = (d.usage?.by_profile || []) as Any[];
  const used = profiles.map((p) => ({ p, u: by.find((x) => x.profile_id === p.id) || {} })).sort((a, b) => (b.u.cost_cents || 0) - (a.u.cost_cents || 0));
  const paid = used.filter((x) => !isLocal(x.p) || x.u.cost_cents);
  const off = ((d.bills?.provider_invoices || []) as Any[]).filter((b) => b.status !== "void" && b.unallocated_cents !== 0);
  const co = (base.dashboard?.company || {}) as Any;
  const p = m.period;
  return (
    <><header className="ph-hd"><div><h1 className="lbl">{m.label}</h1><span className="big44">{failed.finance ? "Not available" : usd(m.cents)}</span><p className="m s">{m.limit != null ? `of a ${usd(m.limit, true)} limit` : "No monthly limit is set"}</p></div>
      <button type="button" className="gear" aria-label="Settings" onClick={() => go("settings")}><Icon n="settings" /></button></header>
      {m.pct != null ? <Meter pct={m.pct} /> : null}
      {paid.length ? <List>{paid.map(({ p: x, u }) => { const cap = x.body?.spend_limit_cents ?? (x.body?.spend_limit_usd != null ? Number(x.body.spend_limit_usd) * 100 : null); return (
        <Row key={x.id} lead={<Ico n={x.body?.provider === "openai" ? "doc" : "idea"} />} t={aiName(x)} s={cap != null ? `Of a ${usd(cap, true)} limit` : "No limit of its own"} end={<span className="n">{usd(u.cost_cents || 0)}</span>} />
      ); })}</List> : null}
      <List>
        {off.map((b) => <Row key={b.id} lead={<Ico n="doc" tone="w" />} t={`One bill is ${centsOff(b.unallocated_cents)} off`} s={words(b.provider)} onClick={() => open("finance", { mode: "manage", group: "provider" })} />)}
        {p ? <Row lead={<Ico n="clock" />} t={`Close ${m.name}`} s={m.days ? `${plural(m.days, "day")} left` : "It ends today"} onClick={canPause(scopes) ? () => ask({ title: `Close ${m.name}?`, text: "Its numbers are locked and can’t be changed afterwards.", yes: "Close it", run: () => run("Closed.", () => api.closeFinanceBudgetPeriod(String(p.id))) }) : undefined} />
          : <Row lead={<Ico n="clock" />} t="Set a monthly limit" s="So spending can’t run away" onClick={() => open("finance", { mode: "manage", group: "period" })} />}
        <Row lead={<Ico n="money" />} t="Bills, statements and credits" s="Every detail" onClick={() => open("finance")} />
      </List>
      <Card><div className="sb"><div><b>Practice money</b><p className="m s">Pretend credits. Never charged</p></div><span className="n">{usd(co.simulated_spend_cents)}</span></div>
        {co.reserved_cents ? <Kv k="Set aside for work under way" num>{usd(co.reserved_cents)}</Kv> : null}</Card>
      <Card>
        <div className="sb"><h2>Investments (Pretend money lab)</h2><Pill tone="a">{`${((d.investments?.portfolios || []) as Any[]).length} portfolio(s)`}</Pill></div>
        {((d.investments?.portfolios || []) as Any[]).length
          ? ((d.investments?.portfolios || []) as Any[]).slice(0, 3).map((item) => (
            <Row key={String(item.portfolio?.id)} t={String(item.portfolio?.name || "Portfolio")}
              s={`${item.portfolio?.mode === "live" ? "Live" : "Pretend"} · ${((Number(item.metrics?.return_bps || 0)) / 100).toFixed(2)}%`}
              end={<span className="n">{usd(item.metrics?.total_value_cents || 0)}</span>} />
          ))
          : <p className="m s">Propose a pretend-money stock &amp; crypto portfolio and trend real-time values on Desk or tap below.</p>}
        <div className="pairc">
          {!d.investments?.departments_ready
            ? <Btn tone="ok" disabled={busy || !canManageOrganization(scopes)} onClick={() => void run("Investment teams active.", () => api.activateInvestmentDepartments())}>Activate teams</Btn>
            : <Btn tone="ok" disabled={busy || !canEnroll(scopes)} onClick={() => void run("Quotes refreshed.", () => api.refreshInvestmentQuotes())}>Refresh quotes</Btn>}
          <Btn tone="pri" disabled={busy || !canEnroll(scopes)} onClick={() => void run("Portfolio proposed.", () => api.proposeInvestmentPortfolio({ name: "Balanced Learning Fund", risk_profile: "balanced", starting_cash_usd: 100000 }))}>Propose portfolio</Btn>
        </div>
      </Card></>
  );
}

// ------------------------------------------------------------------ Settings
const LEVEL: Record<string, string> = { admin: "Can do everything", ceo: "Can do everything", user: "Can look and send you notes", read_only: "Can look, not change" };
const levelOf = (session: SessionInfo | null, scopes: string[] | undefined) =>
  LEVEL[String(session?.access_level || "")] || (canPause(scopes) ? "Can do everything" : "Can look, not change");
export function Settings(props: PageProps) {
  const { v, d, base, scopes, session, api, go, ask, run } = props;
  const ais = ((d.profiles?.profiles || []) as Any[]).filter(aiWorks).length;
  const rules = base.decisions.filter((x) => x.kind === "policy").length;
  const gh = d.github; const bad = base.dashboard?.company?.audit_valid === false;
  const rows: [IconName, string, string, string][] = [
    ["idea", "AI", d.profiles ? `${ais} ready` : "", "settings/ai"],
    ["doc", "Rules", rules ? `${rules === 1 ? "One change" : `${rules} changes`} waiting` : "Nothing waiting", "settings/rules"],
    ["phone", "This phone", levelOf(session, scopes), "settings/phone"],
    ["web", "Connections", !gh ? "GitHub, alerts and news" : gh.configured ? "GitHub is connected" : "GitHub isn’t set up", "settings/connections"],
    ["check", "System", bad ? "Something needs a look" : "Everything important is working", "settings/system"],
    ["clock", "History", "Who did what, and when", "settings/history"],
  ];
  return (
    <><Back to="today" label="Today" go={go} /><h1>Settings</h1>
      <List>{rows.map(([i, t, s, to]) => <Row key={t} lead={<Ico n={i} tone={t === "System" && bad ? "w" : ""} />} t={t} s={s} onClick={() => go(to)} />)}</List>
      {v.paused ? <Btn tone="pri lg" disabled={!canResume(scopes)} onClick={() => void run("The company is open again.", () => api.resume())}>Open the company again</Btn>
        : <Btn tone="stop lg" disabled={!canPause(scopes)} onClick={() => ask({ title: "Pause the company?", text: "No new work starts until you open it again. Nothing is lost.", yes: "Pause the company", danger: true, run: () => run("The company is paused.", () => api.pause()) })}>Pause the company</Btn>}</>
  );
}

export function SettingsPage(props: PageProps & { sub: string }) {
  const { v, d, base, scopes, session, version, api, go, open, ask, run, busy, sub } = props;
  const back = <Back to="settings" label="Settings" go={go} />;
  if (sub === "ai") {
    const ps = (d.profiles?.profiles || []) as Any[]; const n = ps.filter(aiWorks).length;
    return (
      <>{back}<h1>{n ? `${plural(n, "AI")} ${n === 1 ? "is" : "are"} ready` : "No AI is ready yet"}</h1><p className="m">Your people think with these.</p>
        {ps.length ? <List>{ps.map((p) => <Row key={p.id} lead={<Ico n={isLocal(p) ? "box" : "idea"} />} t={aiName(p)} s={isLocal(p) ? "No key needed" : p.credential_configured ? "Connected" : "Needs a key"}
          end={<button type="button" role="switch" aria-checked={Boolean(p.enabled)} aria-label={aiName(p)} className={`sw ${p.enabled ? "on" : ""}`} disabled={busy || !canAssignModels(scopes)}
            onClick={() => void run(p.enabled ? "Turned off." : "Turned on.", () => api.toggleModelProfile(p.id, !p.enabled))} />} />)}</List> : null}
        <Btn tone="ok" onClick={() => open("settings", { section: "agents" })}>Who uses which, and limits</Btn></>
    );
  }
  if (sub === "rules") {
    const g = (v.policy.grants || {}) as Any; const wait = v.needs.filter((x) => x.to.startsWith("today/rule/")); const more = ((d.gov?.delegations || []) as Any[]).filter((x) => x.status === "active");
    return (
      <>{back}<h1>You have the last word</h1><p className="m">These can work without asking, up to a limit.</p>
        {wait.length ? <List>{wait.map((x) => <Row key={x.key} lead={<Ico n="doc" tone="w" />} t={x.t} s={x.s} onClick={() => go(x.to)} />)}</List> : null}
        {Object.keys(g).length ? <List>{Object.keys(g).map((k) => <Row key={k} lead={<Ico n="people" />} t={v.who(k)} s={`${((g[k].actions || []) as string[]).map(words).join(", ")}. Up to ${usd(g[k].per_action_cents, true)} a task`} />)}</List> : <Card><p className="m">Nobody may do anything without asking you.</p></Card>}
        {more.length ? <><h2>For a while</h2><List>{more.map((x) => <Row key={x.id} lead={<Ico n="clock" />} t={v.who(x.grantee)} s={`Up to ${usd(x.budget_cents, true)} in all${x.expires_at ? `, until ${day(x.expires_at)}` : ""}`} />)}</List></> : null}
        <Note>Write new rules on the computer.</Note></>
    );
  }
  if (sub === "phone") {
    return (
      <>{back}<h1>This phone</h1><p className="m">{levelOf(session, scopes)}.</p>
        <Card><Kv k="Can change things">{canPause(scopes) ? "Yes" : "No, only look"}</Kv><Kv k="Alerts">{props.pushOn ? "On" : "Off"}</Kv>{session?.principal_id ? <Kv k="Signed in as">{words(session.principal_id)}</Kv> : null}</Card>
        {props.pushStatus ? <Note>{/VAPID/.test(props.pushStatus) ? "Alerts aren’t set up on the computer yet. This phone still checks every 15 seconds." : props.pushStatus}</Note> : null}
        {props.pushOn ? <Btn disabled={busy} onClick={() => void props.onTestPush()}>Send a test alert</Btn> : <Btn tone="ok" disabled={busy} onClick={() => void props.onEnablePush()}>Turn on alerts</Btn>}
        <Btn onClick={() => open("settings", { section: "connection" })}>Connection details</Btn>
        <Btn tone="stop" onClick={() => ask({ title: "Disconnect this phone?", text: "You’ll need a new square from the computer to connect again.", yes: "Disconnect", danger: true, run: async () => { await props.onDisconnect(); return true; } })}>Disconnect this phone</Btn></>
    );
  }
  if (sub === "connections") {
    const fs = (d.feeds?.feeds || []) as Any[];
    return (
      <>{back}<h1>Connections</h1>
        <List><Row lead={<Ico n="box" />} t="GitHub" s={d.github?.configured ? "Finished code can go there" : "Not set up. Finished code stays on the computer"} end={<Pill tone={d.github?.configured ? "a" : ""}>{d.github?.configured ? "On" : "Off"}</Pill>} />
          <Row lead={<Ico n="phone" />} t="Phone alerts" s={d.push?.configured ? "Your phone buzzes when something needs you" : "Not set up on the computer"} end={<Pill tone={d.push?.configured ? "a" : ""}>{d.push?.configured ? "On" : "Off"}</Pill>} /></List>
        <h2>News sources</h2>{fs.length ? <List>{fs.map((f) => <Row key={f.id} lead={<Ico n="news" />} t={words(f.id)} s={String(f.url || "").replace(/^https:\/\//, "")} end={<Pill tone={f.status === "approved" ? "a" : ""}>{f.status === "approved" ? "On" : f.status === "paused" ? "Paused" : "Removed"}</Pill>} />)}</List> : <Card><p className="m">None added.</p></Card>}
        <Btn tone="ok" onClick={() => open("settings", { section: "feeds" })}>Add or change news sources</Btn></>
    );
  }
  if (sub === "history") {
    return (
      <>{back}<h1>History</h1><p className="m">What’s happening right now.</p>
        {base.activity.length ? <List>{base.activity.map((a) => <Row key={a.id} t={(a.participants || []).map(v.who).slice(0, 2).join(" and ") || v.deptName(a.department_id)} s={`${v.doing(a)}${(a as Any).started_at ? `. Since ${clock((a as Any).started_at)}` : ""}`} />)}</List> : <Card><p className="m">Nothing is happening right now.</p></Card>}
        <Btn onClick={() => open("corporate")}>Scorecard and activity, detailed</Btn></>
    );
  }
  const w = d.workers || {}; const ok = Boolean(w.ready || w.container_dispatch_ready); const hosts = (d.hosts?.hosts || d.hosts?.items || []) as Any[];
  const all: [string, string, () => void][] = [
    ["Time limits and prices", "Technical settings", () => open("settings", { section: "runtime" })], ["Keys on the computer", "Only whether each is set", () => open("settings", { section: "secrets" })],
    ["Other computers", "Add, turn off or remove", () => open("workers")], ["Checks", "Every live status, in full", () => open("diagnostics")],
    ["Everything waiting", "Decisions with full details", () => open("decisions")], ["Questions", "Every open question", () => open("inbox")],
    ["Company status", "Counts and pause", () => open("dashboard")], ["Company plans", "Goals, groups, promotions, staffing", () => open("corporate")],
  ];
  return (
    <>{back}<h1>{base.dashboard?.company?.audit_valid === false ? "Something needs a look" : "Everything important is working"}</h1><p className="m">{version ? `Version ${version}` : "Version not known"}</p>
      <List><Row lead={<Ico n="check" tone={ok ? "a" : ""} />} t="Workers" s={ok ? "Kept apart from your files" : "Not kept apart from your files yet"} />
        {hosts.map((h) => <Row key={h.id} lead={<Ico n="web" tone={h.enabled ? "a" : ""} />} t={h.label} s={h.enabled ? "A second computer" : "Off"} />)}</List>
      <h2>Advanced</h2><List>{all.map(([t, s, on]) => <Row key={t} t={t} s={s} onClick={on} />)}</List></>
  );
}
