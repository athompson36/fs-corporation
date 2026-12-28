import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import type { WorkerCard } from "../api/client";
import { makeView, useScreenData } from "./data";
import { Departments, Hire, Money, NewProject, Office, People, Person, Project, Projects, Settings, SettingsPage, Today, TodayItem, type PageProps } from "./Pages";
import { Btn, Icon, Sheet, type Ask, type IconName } from "./ui";
import { explain } from "./words";
import "./phone.css";

export type PhoneProps = Omit<PageProps, "v" | "d" | "failed" | "ask" | "run" | "busy" | "onMutated"> & {
  route: string[];
  tabs: [string, string][];
  offline: boolean;
  /** The server refused this phone's key, so trying again can't help. */
  signedOut: boolean;
  onRefresh: () => Promise<void>;
  /** The detailed panel to show, when the route is `detail`. */
  detail: { title: string; body: ReactNode } | null;
};

export function Phone(props: PhoneProps) {
  const { route, tabs, api, base, go, offline, signedOut, onRefresh, detail } = props;
  const [place, sub, id] = route;
  const { d, failed, reload } = useScreenData(api, place, base);
  const v = useMemo(() => makeView(base, d), [base, d]);
  const [ask, setAsk] = useState<Ask | null>(null);
  const [busy, setBusy] = useState(false);
  const [say, setSay] = useState<{ text: string; bad?: boolean } | null>(null);
  const [card, setCard] = useState<WorkerCard | null>(null);

  useEffect(() => {
    if (!say) return;
    const t = setTimeout(() => setSay(null), say.bad ? 8000 : 3500);
    return () => clearTimeout(t);
  }, [say]);

  const personId = place === "people" && sub && !["departments", "hire"].includes(sub) ? sub : null;
  useEffect(() => {
    setCard(null);
    if (!personId) return;
    let off = false;
    api.workerCard(personId).then((c) => { if (!off) setCard(c); }).catch(() => { /* the page shows what it has */ });
    return () => { off = true; };
  }, [api, personId]);

  const path = route.join("/");
  useEffect(() => { window.scrollTo(0, 0); }, [path]);

  const onMutated = useCallback(async () => { await Promise.all([onRefresh(), reload()]); }, [onRefresh, reload]);
  const run = async (done: string, fn: () => Promise<unknown>, then?: string) => {
    setBusy(true);
    try {
      await fn();
      if (then) go(then);
      setSay({ text: done });
      await onMutated();
      return true;
    } catch (e) {
      setSay({ text: explain(e), bad: true });
      return false;
    } finally {
      setBusy(false);
    }
  };

  const p: PageProps = { ...props, v, d, failed, busy, ask: setAsk, run, onMutated };
  let page: ReactNode;
  if (signedOut) page = <><h1>This phone was signed out</h1><p className="m">Make a new square on the computer, under Settings, Phones. Then connect this phone again.</p><Btn tone="pri lg" onClick={() => void props.onDisconnect()}>Connect again</Btn></>;
  else if (!base.dashboard) page = <><h1>{offline ? "Can’t reach the company" : "One moment"}</h1><p className="m">{offline ? "Check that the computer is on and that you’re on the same network." : "Getting the latest."}</p>{offline ? <Btn tone="pri lg" onClick={() => void onRefresh()}>Try again</Btn> : null}</>;
  else if (place === "detail" && detail) page = <><button type="button" className="bk" onClick={() => window.history.back()}><Icon n="back" size={20} />Back</button><h1>{detail.title}</h1><div className="old">{detail.body}</div></>;
  else if (place === "office") page = <Office {...p} />;
  else if (place === "projects") page = sub === "new" ? <NewProject {...p} /> : sub ? <Project {...p} id={sub} /> : <Projects {...p} />;
  else if (place === "people") page = sub === "departments" ? <Departments {...p} /> : sub === "hire" ? <Hire {...p} /> : sub ? <Person {...p} id={sub} card={card} /> : <People {...p} />;
  else if (place === "money") page = <Money {...p} />;
  else if (place === "settings") page = sub ? <SettingsPage {...p} sub={sub} /> : <Settings {...p} />;
  else page = sub ? <TodayItem key={path} {...p} kind={sub} id={id || ""} /> : <Today {...p} />;

  return (
    <div className="fsx">
      <main>
        {offline && !signedOut && base.dashboard ? <p className="off" role="status">Can’t reach the company. This is what we last saw.</p> : null}
        {page}
      </main>
      <nav className="bar5" aria-label="Primary">
        {tabs.map(([k, label]) => (
          <button key={k} type="button" className={place === k ? "on" : ""} aria-current={place === k ? "page" : undefined} onClick={() => go(k)}>
            {k === "today" && v.needs.length ? <span className="bdg" aria-label={`${v.needs.length} waiting`}>{v.needs.length}</span> : null}
            <Icon n={k as IconName} size={24} />{label}
          </button>
        ))}
      </nav>
      {ask ? <Sheet ask={ask} busy={busy} onClose={() => setAsk(null)} /> : null}
      <div className={`tst ${say?.bad ? "bad" : ""}`} role={say?.bad ? "alert" : "status"} hidden={!say}>{say?.text}</div>
    </div>
  );
}
