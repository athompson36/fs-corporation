import { useEffect, useRef, type ReactNode } from "react";
import type { WorkerSpriteData } from "../api/client";
import { SpriteAvatar } from "../world/SpriteAvatar";

const PATHS: Record<string, string> = {
  today: "M8 4h8a4 4 0 0 1 4 4v8a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4V8a4 4 0 0 1 4-4zM8.5 12l2.5 2.5 4.5-5",
  office: "M4 21V5l8-2v18M12 9l8 2v10M3 21h18M8 8v.01M8 12v.01M8 16v.01M16 15v.01",
  projects: "M3 6h6l2 2h10v11H3z",
  people: "M12.5 8a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0M3 20c0-4 3-6 6-6s6 2 6 6M16 5a3.5 3.5 0 0 1 0 6.5M21 20c0-3-1.5-5-4-5.7",
  money: "M6 6h12a3 3 0 0 1 3 3v7a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3V9a3 3 0 0 1 3-3M3 11h18",
  settings: "M15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2 2M16.4 16.4l2 2M5.6 18.4l2-2M16.4 7.6l2-2",
  q: "M4 5h16v11H9l-5 4z",
  doc: "M6 3h9l4 4v14H6zM9 12h6M9 16h6",
  idea: "M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 11h7A6 6 0 0 0 12 3",
  up: "M12 19V5M6 11l6-6 6 6",
  room: "M4 20V4h16v16zM4 12h7M11 4v5M11 20v-4",
  chev: "m9 6 6 6-6 6",
  back: "m15 6-6 6 6 6",
  plus: "M12 5v14M5 12h14",
  check: "m5 12.5 4.5 4.5L19 7.5",
  clock: "M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0M12 8v4l3 2",
  chip: "M8 6h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2M9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3",
  web: "M5 5h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2M3 9h18",
  phone: "M9.5 3h5A2.5 2.5 0 0 1 17 5.5v13a2.5 2.5 0 0 1-2.5 2.5h-5A2.5 2.5 0 0 1 7 18.5v-13A2.5 2.5 0 0 1 9.5 3M11 18h2",
  news: "M4 5h13v14H6a2 2 0 0 1-2-2zM17 9h3v8a2 2 0 0 1-2 2M7.5 9h6M7.5 13h6",
  flag: "M6 21V4h11l-2 4 2 4H6",
  box: "m12 3 8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9",
};
export type IconName = keyof typeof PATHS;

export function Icon({ n, size = 22 }: { n: IconName; size?: number }) {
  return <svg className="i" width={size} height={size} viewBox="0 0 24 24" aria-hidden="true"><path d={PATHS[n]} /></svg>;
}

export const Ico = ({ n, tone = "" }: { n: IconName; tone?: "" | "w" | "a" }) => (
  <span className={`ico ${tone}`}><Icon n={n} /></span>
);

export type Someone = { id: string; display_name: string; sprite?: WorkerSpriteData | null };
export const Face = ({ p, size = 42 }: { p: Someone; size?: number }) => (
  <span className="face" style={{ width: size, height: size }}>
    <SpriteAvatar employeeId={p.id} displayName={p.display_name} sprite={p.sprite} size={size * 1.24} />
  </span>
);

export const Pill = ({ children, tone = "" }: { children: ReactNode; tone?: string }) => <span className={`pill ${tone}`}>{children}</span>;
export const Card = ({ children, className = "" }: { children: ReactNode; className?: string }) => <div className={`crd ${className}`}>{children}</div>;
export const List = ({ children }: { children: ReactNode }) => <div className="crd lst">{children}</div>;
export const Kv = ({ k, children, num }: { k: ReactNode; children: ReactNode; num?: boolean }) => (
  <div className="kv"><span className="m">{k}</span><span className={num ? "n" : "v"}>{children}</span></div>
);
export const Meter = ({ pct }: { pct: number }) => (
  <div className="mtr"><i className={pct >= 90 ? "y" : ""} style={{ width: `${Math.max(0, Math.min(100, pct))}%` }} /></div>
);

export function Row({ lead, t, s, end, onClick }: {
  lead?: ReactNode; t: ReactNode; s?: ReactNode; end?: ReactNode; onClick?: () => void;
}) {
  const body = <>{lead}<span className="t"><b>{t}</b>{s ? <span className="m s">{s}</span> : null}</span>{end}{onClick && !end ? <span className="m"><Icon n="chev" size={20} /></span> : null}</>;
  return onClick ? <button type="button" className="rw" onClick={onClick}>{body}</button> : <div className="rw">{body}</div>;
}

export function Btn({ children, tone = "", icon, onClick, disabled, submit }: {
  children: ReactNode; tone?: string; icon?: IconName; onClick?: () => void; disabled?: boolean; submit?: boolean;
}) {
  return (
    <button type={submit ? "submit" : "button"} className={`bt ${tone}`} onClick={onClick} disabled={disabled}>
      {icon ? <Icon n={icon} size={20} /> : null}{children}
    </button>
  );
}

export type Ask = { title: string; text: string; yes: string; danger?: boolean; reason?: boolean; run: (reason: string) => Promise<boolean> };

/** A yes or no sheet. Nothing happens until the owner taps the named button. */
export function Sheet({ ask, busy, onClose }: { ask: Ask; busy: boolean; onClose: () => void }) {
  const box = useRef<HTMLDialogElement>(null);
  useEffect(() => { const d = box.current; if (d && !d.open) d.showModal(); }, []);
  return (
    <dialog ref={box} className="sheet" onClose={onClose} aria-labelledby="sheet-title">
      <form onSubmit={async (e) => {
        e.preventDefault();
        const reason = String(new FormData(e.currentTarget).get("reason") || "").trim();
        if (await ask.run(reason)) onClose();
      }}>
        <h2 id="sheet-title">{ask.title}</h2>
        <p className="m">{ask.text}</p>
        {ask.reason ? <label>Your reason<textarea name="reason" required rows={2} /></label> : null}
        <div className="stack">
          <Btn tone={ask.danger ? "red" : "pri"} submit disabled={busy}>{busy ? "One moment" : ask.yes}</Btn>
          <Btn onClick={onClose}>Never mind</Btn>
        </div>
      </form>
    </dialog>
  );
}
