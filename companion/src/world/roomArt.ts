export type RoomTheme = {
  kind: string;
  label: string;
  floorA: string;
  wallLeft: string;
  wallRight: string;
  trim: string;
  accent: string;
};

export const ROOM_THEMES: Record<string, RoomTheme> = {
  conference: {
    kind: "conference",
    label: "Boardroom",
    floorA: "#1d3566",
    wallLeft: "#1e3a8a",
    wallRight: "#172d6b",
    trim: "#93c5fd",
    accent: "#60a5fa",
  },
  workstation: {
    kind: "workstation",
    label: "Engineering Studio",
    floorA: "#133a5c",
    wallLeft: "#0f4c75",
    wallRight: "#0b3857",
    trim: "#38bdf8",
    accent: "#0ea5e9",
  },
  inspection: {
    kind: "inspection",
    label: "Quality Lab",
    floorA: "#10423b",
    wallLeft: "#0f5c4e",
    wallRight: "#0b443a",
    trim: "#34d399",
    accent: "#10b981",
  },
  atelier: {
    kind: "atelier",
    label: "Design Studio",
    floorA: "#3b2466",
    wallLeft: "#4c1d95",
    wallRight: "#3b1575",
    trim: "#d8b4fe",
    accent: "#a855f7",
  },
  studio: {
    kind: "studio",
    label: "Media Studio",
    floorA: "#4a1d4f",
    wallLeft: "#6b215f",
    wallRight: "#521849",
    trim: "#f0abfc",
    accent: "#e879f9",
  },
  campaign: {
    kind: "campaign",
    label: "Marketing Suite",
    floorA: "#193b6b",
    wallLeft: "#1e4b85",
    wallRight: "#163866",
    trim: "#7dd3fc",
    accent: "#38bdf8",
  },
  product: {
    kind: "product",
    label: "Product Lab",
    floorA: "#1f3666",
    wallLeft: "#2c4885",
    wallRight: "#203666",
    trim: "#a5b4fc",
    accent: "#818cf8",
  },
  sales: {
    kind: "sales",
    label: "Sales Suite",
    floorA: "#3e331c",
    wallLeft: "#5c4820",
    wallRight: "#463718",
    trim: "#fde68a",
    accent: "#f5b942",
  },
  finance: {
    kind: "finance",
    label: "Finance Office",
    floorA: "#113c36",
    wallLeft: "#165249",
    wallRight: "#103e37",
    trim: "#6ee7b7",
    accent: "#10b981",
  },
  compliance: {
    kind: "compliance",
    label: "Compliance Office",
    floorA: "#283247",
    wallLeft: "#334155",
    wallRight: "#263142",
    trim: "#cbd5e1",
    accent: "#94a3b8",
  },
  training: {
    kind: "training",
    label: "Training Center",
    floorA: "#2f275c",
    wallLeft: "#3f3180",
    wallRight: "#2f2461",
    trim: "#c4b5fd",
    accent: "#8b5cf6",
  },
  rack: {
    kind: "rack",
    label: "Operations Center",
    floorA: "#132f42",
    wallLeft: "#16425b",
    wallRight: "#103145",
    trim: "#67e8f9",
    accent: "#06b6d4",
  },
  facilities: {
    kind: "facilities",
    label: "Facilities Office",
    floorA: "#3a3022",
    wallLeft: "#52412c",
    wallRight: "#3d3020",
    trim: "#fcd34d",
    accent: "#f59e0b",
  },
  support: {
    kind: "support",
    label: "Support Center",
    floorA: "#183a54",
    wallLeft: "#1e4d70",
    wallRight: "#163b57",
    trim: "#7dd3fc",
    accent: "#38bdf8",
  },
  library: {
    kind: "library",
    label: "Knowledge Library",
    floorA: "#2c254d",
    wallLeft: "#3b3066",
    wallRight: "#2b234d",
    trim: "#c4b5fd",
    accent: "#a78bfa",
  },
  desk: {
    kind: "desk",
    label: "Workspace",
    floorA: "#1c2f4f",
    wallLeft: "#253c63",
    wallRight: "#1b2d4d",
    trim: "#93c5fd",
    accent: "#3b82f6",
  },
};

export function furnitureKind(roomType?: string | null): string {
  const t = String(roomType || "").toLowerCase();
  if (t.includes("quality") || t.includes("qc") || t.includes("inspect")) return "inspection";
  if (t.includes("design") || t.includes("art") || t.includes("atelier")) return "atelier";
  if (t.includes("media") || t.includes("audio") || t.includes("video")) return "studio";
  if (t.includes("market") || t.includes("campaign")) return "campaign";
  if (t.includes("product") || t.includes("research")) return "product";
  if (t.includes("sales") || t.includes("client")) return "sales";
  if (t.includes("finance") || t.includes("treasury") || t.includes("accounting")) return "finance";
  if (t.includes("compliance") || t.includes("legal") || t.includes("audit")) return "compliance";
  if (t.includes("train") || t.includes("people") || t.includes("hr")) return "training";
  if (t.includes("ops") || t.includes("operations") || t.includes("infra") || t.includes("server")) return "rack";
  if (t.includes("construct") || t.includes("facilit")) return "facilities";
  if (t.includes("support") || t.includes("success")) return "support";
  if (t.includes("library") || t.includes("knowledge")) return "library";
  if (t.includes("engine") || t.includes("hardware") || t.includes("dev")) return "workstation";
  if (t.includes("executive") || t.includes("ceo") || t.includes("board") || t.includes("strategy")) return "conference";
  return "desk";
}

export function themeForRoom(roomType?: string | null): RoomTheme {
  return ROOM_THEMES[furnitureKind(roomType)] || ROOM_THEMES.desk;
}
