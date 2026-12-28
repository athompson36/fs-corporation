import { useEffect, useId, useMemo, useState } from "react";
import { resolveSpriteBlobUrl, type CustomSpriteImageMeta, type SpriteSetSpec, type WorkerSpriteData } from "../api/client";

function useCustomSpriteUrl(customImage: CustomSpriteImageMeta | null | undefined): string | null {
  const [url, setUrl] = useState<string | null>(null);
  const key = customImage?.url ? `${customImage.url}#${customImage.sha256 || ""}` : "";
  useEffect(() => {
    let active = true;
    if (!customImage?.url) {
      setUrl(null);
      return () => { active = false; };
    }
    resolveSpriteBlobUrl(customImage).then((resolved) => {
      if (active) setUrl(resolved);
    });
    return () => { active = false; };
  }, [key]);
  return url;
}

type PaletteSpec = {
  primary: string;
  secondary: string;
  highlight: string;
  trim: string;
  accent: string;
};

const PALETTES: Record<string, PaletteSpec> = {
  lagoon: { primary: "#0891b2", secondary: "#155e75", highlight: "#a5f3fc", trim: "#083344", accent: "#22d3ee" },
  orchid: { primary: "#c026d3", secondary: "#86198f", highlight: "#f5d0fe", trim: "#4a044e", accent: "#e879f9" },
  copper: { primary: "#ea580c", secondary: "#9a3412", highlight: "#fed7aa", trim: "#431407", accent: "#fb923c" },
  aurora: { primary: "#10b981", secondary: "#047857", highlight: "#6ee7b7", trim: "#064e3b", accent: "#34d399" },
  cosmic: { primary: "#3b82f6", secondary: "#1d4ed8", highlight: "#93c5fd", trim: "#172554", accent: "#60a5fa" },
  ultraviolet: { primary: "#8b5cf6", secondary: "#6d28d9", highlight: "#d8b4fe", trim: "#3b0764", accent: "#a78bfa" },
  neutral: { primary: "#64748b", secondary: "#475569", highlight: "#cbd5e1", trim: "#1e293b", accent: "#94a3b8" },
  amber: { primary: "#f59e0b", secondary: "#b45309", highlight: "#fde68a", trim: "#451a03", accent: "#fbbf24" },
  crimson: { primary: "#f43f5e", secondary: "#be123c", highlight: "#fda4af", trim: "#4c0519", accent: "#fb7185" },
};

const HEAD_TONES = [
  { face: "#f3d5c0", shade: "#d4a98e", hair: "#1e293b" },
  { face: "#e7bc98", shade: "#c5926b", hair: "#312e81" },
  { face: "#c99774", shade: "#a27150", hair: "#18181b" },
  { face: "#9c6b4f", shade: "#784c35", hair: "#0f172a" },
  { face: "#dce7f7", shade: "#a9bddb", hair: "#334155" },
];

export const ACTIVITY_COLORS: Record<string, string> = {
  work: "#38bdf8",
  review: "#34d399",
  meeting: "#a78bfa",
  cross_department: "#22d3ee",
  context_request: "#f5b942",
};

function hashStr(value: string): number {
  let h = 2166136261;
  for (let i = 0; i < value.length; i += 1) {
    h ^= value.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return Math.abs(h);
}

function initialsOf(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

function extractAccessories(raw: WorkerSpriteData["accessories"] | undefined): {
  eyewear: string[];
  headwear: string[];
  badge: string[];
} {
  const out = { eyewear: [] as string[], headwear: [] as string[], badge: [] as string[] };
  if (!raw) return out;
  if (Array.isArray(raw)) {
    for (const v of raw) {
      const s = String(v);
      if (["glasses", "visor", "monocle", "safety-goggles"].includes(s)) out.eyewear.push(s);
      else if (["headset", "cap", "beanie", "beret", "hardhat", "fedora"].includes(s)) out.headwear.push(s);
      else out.badge.push(s);
    }
    return out;
  }
  for (const [layer, value] of Object.entries(raw)) {
    const list = Array.isArray(value) ? value : value ? [value] : [];
    if (layer === "eyewear") out.eyewear.push(...list.map(String));
    else if (layer === "headwear") out.headwear.push(...list.map(String));
    else if (layer === "badge") out.badge.push(...list.map(String));
  }
  return out;
}

export function SpriteFigureGroup({
  employeeId,
  displayName,
  sprite,
  activityKind,
}: {
  employeeId: string;
  displayName: string;
  sprite: WorkerSpriteData | null | undefined;
  activityKind?: string | null;
}) {
  const pal = PALETTES[(sprite?.palette || "cosmic")] || PALETTES.cosmic;
  const tone = HEAD_TONES[hashStr(employeeId || displayName) % HEAD_TONES.length];
  const acc = extractAccessories(sprite?.accessories);
  const actColor = activityKind ? ACTIVITY_COLORS[activityKind] : null;
  const covered = acc.headwear.some((h) => ["cap", "beanie", "hardhat"].includes(h));
  const customUrl = useCustomSpriteUrl(sprite?.custom_image);
  const clipId = useId();

  return (
    <g>
      <ellipse cx={0} cy={17.5} rx={11} ry={4.2} fill="rgba(2,6,23,0.55)" />
      {actColor && (
        <g>
          <ellipse cx={0} cy={17.5} rx={14.5} ry={5.8} fill="none" stroke={actColor} strokeWidth={1.4} opacity={0.9} />
          <circle cx={0} cy={-31} r={4.8} fill="#0c1220" stroke={actColor} strokeWidth={1.2} />
          <circle cx={0} cy={-31} r={1.8} fill={actColor} />
        </g>
      )}
      {customUrl ? (
        <g>
          <defs>
            <clipPath id={clipId}>
              <rect x={-16} y={-26} width={32} height={43} rx={5} />
            </clipPath>
          </defs>
          <image href={customUrl} x={-16} y={-26} width={32} height={43} preserveAspectRatio="xMidYMid meet" clipPath={`url(#${clipId})`} />
        </g>
      ) : !sprite ? (
        <g>
          <path
            d="M -10 16 C -11 6 -10 -3 0 -4 C 10 -3 11 6 10 16 Z"
            fill="rgba(100,116,139,0.32)"
            stroke="#94a3b8"
            strokeWidth={1.2}
            strokeDasharray="2.5 2"
          />
          <circle
            cx={0}
            cy={-13.5}
            r={8.5}
            fill="rgba(100,116,139,0.32)"
            stroke="#94a3b8"
            strokeWidth={1.2}
            strokeDasharray="2.5 2"
          />
          <text
            x={0}
            y={-11}
            textAnchor="middle"
            fill="#cbd5e1"
            fontSize={6.5}
            fontWeight={600}
          >
            {initialsOf(displayName || employeeId)}
          </text>
        </g>
      ) : (
        <g>
          {sprite.body === "tailored" ? (
            <g>
              <path d="M -11 16 L -13 4 C -13 -2 -8 -5 0 -5 C 8 -5 13 -2 13 4 L 11 16 Z" fill={pal.secondary} stroke={pal.highlight} strokeWidth={1} />
              <polygon points="-4,-4 4,-4 0,6" fill="#e8eef8" />
              <polygon points="-1.2,-3 1.2,-3 1.8,6 0,9 -1.8,6" fill={pal.accent} />
            </g>
          ) : sprite.body === "labcoat" ? (
            <g>
              <path d="M -12 16 L -12 3 C -12 -3 -7 -5 0 -5 C 7 -5 12 -3 12 3 L 12 16 Z" fill="#e2e8f0" stroke={pal.highlight} strokeWidth={1} />
              <polygon points="-4,-5 4,-5 3,16 -3,16" fill={pal.primary} />
            </g>
          ) : sprite.body === "smock" ? (
            <g>
              <path d="M -12 16 L -12 3 C -12 -3 -7 -5 0 -5 C 7 -5 12 -3 12 3 L 12 16 Z" fill={pal.secondary} stroke={pal.highlight} strokeWidth={1} />
              <path d="M -8 -2 L 8 -2 L 10 16 L -10 16 Z" fill={pal.primary} />
            </g>
          ) : sprite.body === "square" ? (
            <g>
              <rect x={-12} y={-5} width={24} height={21} rx={4} fill={pal.primary} stroke={pal.highlight} strokeWidth={1} />
              <rect x={-12} y={-5} width={24} height={4} rx={2} fill={pal.secondary} />
            </g>
          ) : sprite.body === "varsity" ? (
            <g>
              <rect x={-12} y={-5} width={24} height={21} rx={4} fill={pal.primary} stroke={pal.highlight} />
              <path d="M-10 0 L-10 12 M10 0 L10 12 M-8 13 H8" stroke={pal.highlight} strokeWidth={3} />
              <path d="M-5 -4 L0 0 L5 -4 M0 0 V16" stroke={pal.trim} fill="none" />
            </g>
          ) : sprite.body === "hoodie" ? (
            <g>
              <path d="M -12 16 L -12 3 C -12 -3 -7 -6 0 -6 C 7 -6 12 -3 12 3 L 12 16 Z" fill={pal.primary} stroke={pal.highlight} strokeWidth={1} />
              <path d="M -7 -4 Q 0 1 7 -4" fill="none" stroke={pal.highlight} strokeWidth={1.4} />
            </g>
          ) : (
            <path d="M -11 16 C -13 10 -13 1 -10 -3 C -7 -6 7 -6 10 -3 C 13 1 13 10 11 16 Z" fill={pal.primary} stroke={pal.highlight} strokeWidth={1} />
          )}

          <rect x={-2.4} y={-7.2} width={4.8} height={3.4} rx={1} fill={tone.shade} />
          <circle cx={0} cy={-14} r={8.8} fill={tone.face} stroke={pal.highlight} strokeWidth={0.9} />
          {!covered && (
            <path d="M -8.6 -15.5 C -8.6 -23.5 8.6 -23.5 8.6 -15.5 C 5 -19 -5 -19 -8.6 -15.5 Z" fill={tone.hair} />
          )}
          <circle cx={-3.1} cy={-14.2} r={1.25} fill="#0f172a" />
          <circle cx={3.1} cy={-14.2} r={1.25} fill="#0f172a" />
          <circle cx={-2.7} cy={-14.6} r={0.42} fill="#ffffff" />
          <circle cx={3.5} cy={-14.6} r={0.42} fill="#ffffff" />
          <path d="M -2.3 -10.5 Q 0 -8.9 2.3 -10.5" fill="none" stroke={tone.shade} strokeWidth={1} strokeLinecap="round" />

          {acc.eyewear.includes("glasses") && (
            <g>
              <rect x={-7.5} y={-16.5} width={6} height={4.2} rx={1.4} fill="rgba(147,197,253,0.22)" stroke="#e8eef8" strokeWidth={1.1} />
              <rect x={1.5} y={-16.5} width={6} height={4.2} rx={1.4} fill="rgba(147,197,253,0.22)" stroke="#e8eef8" strokeWidth={1.1} />
              <line x1={-1.5} y1={-14.5} x2={1.5} y2={-14.5} stroke="#e8eef8" strokeWidth={1} />
            </g>
          )}
          {acc.eyewear.includes("visor") && (
            <rect x={-9} y={-17.2} width={18} height={5.2} rx={2.4} fill="rgba(56,189,248,0.55)" stroke="#bae6fd" strokeWidth={1.1} />
          )}
          {acc.eyewear.includes("monocle") && (
            <circle cx={4.2} cy={-14.4} r={3.1} fill="rgba(253,230,138,0.18)" stroke="#f5b942" strokeWidth={1.1} />
          )}
          {acc.eyewear.includes("safety-goggles") && (
            <rect x={-8.5} y={-17.2} width={17} height={5.4} rx={2.2} fill="rgba(52,211,153,0.26)" stroke="#94a3b8" strokeWidth={1.3} />
          )}

          {acc.headwear.includes("headset") && (
            <g>
              <path d="M -10 -15 C -10 -25 10 -25 10 -15" fill="none" stroke="#cbd5e1" strokeWidth={1.8} />
              <rect x={-11.5} y={-17.5} width={3} height={6} rx={1.4} fill="#334155" stroke={pal.highlight} strokeWidth={0.8} />
              <rect x={8.5} y={-17.5} width={3} height={6} rx={1.4} fill="#334155" stroke={pal.highlight} strokeWidth={0.8} />
              <circle cx={1.6} cy={-9.5} r={1.2} fill="#34d399" />
            </g>
          )}
          {acc.headwear.includes("cap") && (
            <g>
              <path d="M -10 -18 C -10 -25 10 -25 10 -18 Z" fill={pal.primary} stroke={pal.highlight} strokeWidth={0.9} />
              <path d="M -11 -18 L 13 -17.5 C 12 -15.8 -6 -16 -11 -18 Z" fill={pal.secondary} />
            </g>
          )}
          {acc.headwear.includes("beanie") && (
            <g>
              <path d="M -9.8 -17 C -9.8 -26 9.8 -26 9.8 -17 Z" fill={pal.primary} stroke={pal.highlight} strokeWidth={0.9} />
              <circle cx={0} cy={-25.2} r={2.2} fill={pal.highlight} />
            </g>
          )}
          {acc.headwear.includes("fedora") && (
            <g>
              <path d="M-9 -18 L-7 -26 L0 -24 L7 -26 L9 -18Z" fill={pal.trim} stroke={pal.highlight} />
              <rect x={-13} y={-20} width={26} height={3} rx={1} fill={pal.accent} />
            </g>
          )}
          {acc.headwear.includes("beret") && (
            <ellipse cx={-1} cy={-21.5} rx={11.5} ry={4.2} fill={pal.primary} stroke={pal.highlight} strokeWidth={0.9} />
          )}
          {acc.headwear.includes("hardhat") && (
            <g>
              <path d="M -10.5 -18 C -10.5 -26.5 10.5 -26.5 10.5 -18 Z" fill="#f5b942" stroke="#fef08a" strokeWidth={0.9} />
              <rect x={-12} y={-19} width={24} height={2.6} rx={1.2} fill="#d97706" />
            </g>
          )}

          {acc.badge.length > 0 && (
            <circle cx={6.5} cy={2} r={2.8} fill="#f5b942" stroke="#fef08a" strokeWidth={0.7} />
          )}
        </g>
      )}
    </g>
  );
}

export function SpriteAvatar({
  employeeId,
  displayName,
  sprite,
  size = 84,
  activityKind,
}: {
  employeeId: string;
  displayName: string;
  sprite: WorkerSpriteData | null | undefined;
  size?: number;
  activityKind?: string | null;
}) {
  const pal = PALETTES[(sprite?.palette || "neutral")] || PALETTES.neutral;
  const customUrl = useCustomSpriteUrl(sprite?.custom_image);
  const clipId = useId();
  return (
    <svg
      viewBox="-30 -40 60 72"
      width={size}
      height={Math.round(size * 1.15)}
      role="img"
      aria-label={`${displayName || employeeId} ${sprite ? "sprite portrait" : "neutral placeholder"}`}
      style={{ display: "block", borderRadius: "0.7rem", flex: "0 0 auto" }}
    >
      <rect x={-28} y={-38} width={56} height={68} rx={10} fill="#0c1220" stroke={pal.highlight} strokeWidth={0.9} />
      {customUrl ? (
        <g>
          <defs>
            <clipPath id={clipId}>
              <rect x={-26} y={-36} width={52} height={64} rx={8} />
            </clipPath>
          </defs>
          <image href={customUrl} x={-26} y={-36} width={52} height={64} preserveAspectRatio="xMidYMid meet" clipPath={`url(#${clipId})`} />
        </g>
      ) : (
        <g transform="translate(0, 2) scale(1.22)">
          <SpriteFigureGroup
            employeeId={employeeId}
            displayName={displayName}
            sprite={sprite}
            activityKind={activityKind}
          />
        </g>
      )}
    </svg>
  );
}

export function SpriteCustomizer({
  employeeId,
  displayName,
  initialSprite,
  spriteSets,
  canManage,
  onSave,
}: {
  employeeId: string;
  displayName: string;
  initialSprite: WorkerSpriteData | null | undefined;
  spriteSets: SpriteSetSpec[];
  canManage: boolean;
  onSave: (payload: {
    sprite_set: string;
    body: string;
    palette: string;
    accessories: Record<string, string>;
  }) => Promise<void>;
}) {
  const fallbackSet: SpriteSetSpec = spriteSets[0] || {
    id: "default",
    body: ["round", "square"],
    allowed_palettes: ["aurora", "cosmic", "neutral"],
    layers: { eyewear: ["glasses"], headwear: ["headset", "cap"] },
  };
  const [spriteSet, setSpriteSet] = useState(initialSprite?.sprite_set || fallbackSet.id);
  const spec = useMemo(
    () => spriteSets.find((s) => s.id === spriteSet) || fallbackSet,
    [spriteSets, spriteSet, fallbackSet],
  );
  const [body, setBody] = useState(initialSprite?.body || spec.body[0] || "round");
  const [palette, setPalette] = useState(initialSprite?.palette || spec.allowed_palettes[0] || "cosmic");
  const [accessories, setAccessories] = useState<Record<string, string>>(() => {
    if (initialSprite?.accessories && !Array.isArray(initialSprite.accessories)) {
      const next: Record<string, string> = {};
      for (const [k, v] of Object.entries(initialSprite.accessories)) {
        if (typeof v === "string" && v) next[k] = v;
        else if (Array.isArray(v) && v[0]) next[k] = String(v[0]);
      }
      return next;
    }
    return {};
  });
  const [saving, setSaving] = useState(false);

  const effectiveBody = spec.body.includes(body) ? body : spec.body[0];
  const effectivePalette = spec.allowed_palettes.includes(palette) ? palette : spec.allowed_palettes[0];

  const previewSprite: WorkerSpriteData = {
    sprite_set: spec.id,
    body: effectiveBody,
    palette: effectivePalette,
    accessories,
  };

  if (!canManage) return null;

  return (
    <div style={{ borderTop: "1px solid var(--glass-border)", marginTop: "0.75rem", paddingTop: "0.7rem" }}>
      <div style={{ display: "flex", gap: "0.75rem", alignItems: "center", marginBottom: "0.5rem" }}>
        <SpriteAvatar employeeId={employeeId} displayName={displayName} sprite={previewSprite} size={76} />
        <div>
          <strong>Sprite studio</strong>
          <div className="muted">
            {spec.id} · {effectiveBody} · {effectivePalette}
          </div>
        </div>
      </div>

      <label>Sprite set</label>
      <div className="chip-row">
        {spriteSets.map((s) => (
          <button
            key={s.id}
            type="button"
            className={`chip ${s.id === spec.id ? "primary" : ""}`}
            onClick={() => {
              setSpriteSet(s.id);
              setBody(s.body[0] || "round");
              setPalette(s.allowed_palettes[0] || "cosmic");
              setAccessories({});
            }}
          >
            {s.id}
          </button>
        ))}
      </div>

      <label>Body</label>
      <div className="chip-row">
        {spec.body.map((b) => (
          <button
            key={b}
            type="button"
            className={`chip ${b === effectiveBody ? "primary" : ""}`}
            onClick={() => setBody(b)}
          >
            {b}
          </button>
        ))}
      </div>

      <label>Palette</label>
      <div className="chip-row">
        {spec.allowed_palettes.map((p) => (
          <button
            key={p}
            type="button"
            className={`chip ${p === effectivePalette ? "primary" : ""}`}
            onClick={() => setPalette(p)}
          >
            {p}
          </button>
        ))}
      </div>

      {Object.entries(spec.layers || {}).map(([layer, choices]) => (
        <div key={layer}>
          <label>{layer}</label>
          <div className="chip-row">
            <button
              type="button"
              className={`chip ${!accessories[layer] ? "primary" : ""}`}
              onClick={() => setAccessories((prev) => {
                const next = { ...prev };
                delete next[layer];
                return next;
              })}
            >
              none
            </button>
            {choices.map((val) => (
              <button
                key={val}
                type="button"
                className={`chip ${accessories[layer] === val ? "primary" : ""}`}
                onClick={() => setAccessories((prev) => ({ ...prev, [layer]: val }))}
              >
                {val}
              </button>
            ))}
          </div>
        </div>
      ))}

      <div className="actions">
        <button
          type="button"
          className="primary"
          disabled={saving}
          onClick={async () => {
            setSaving(true);
            try {
              await onSave({
                sprite_set: spec.id,
                body: effectiveBody,
                palette: effectivePalette,
                accessories,
              });
            } finally {
              setSaving(false);
            }
          }}
        >
          {saving ? "Saving…" : "Save sprite"}
        </button>
      </div>
    </div>
  );
}
