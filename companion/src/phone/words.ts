/** Plain-language helpers for the phone. Figures come straight from the API; missing ones say so. */
export const cap = (s: string) => (s ? s[0].toUpperCase() + s.slice(1) : "");
export const words = (id: unknown) => cap(String(id ?? "").replace(/[-_]+/g, " ").trim());
export const title = (id: unknown) =>
  String(id ?? "").replace(/[-_]+/g, " ").trim().replace(/(^|\s)\S/g, (c) => c.toUpperCase());
export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const slug = (s: string) => s.toLowerCase().trim().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 48);

export function usd(cents: unknown, round = false): string {
  const n = Number(cents);
  if (cents == null || !Number.isFinite(n)) return "Not known";
  return new Intl.NumberFormat("en-US", {
    style: "currency", currency: "USD", minimumFractionDigits: round && n % 100 === 0 ? 0 : 2,
  }).format(n / 100).replace("-", "−");
}

export function day(iso: unknown): string {
  const d = new Date(String(iso ?? ""));
  return iso && !Number.isNaN(d.getTime()) ? d.toLocaleDateString("en-US", {
    month: "long", day: "numeric",
    // Exactly midnight UTC means a calendar date; the time zone must not move it a day.
    ...(/T00:00(:00(\.0+)?)?(Z|\+00:00)$/.test(String(iso)) ? { timeZone: "UTC" } : {}),
  }) : "";
}

export function clock(iso: unknown): string {
  const d = new Date(String(iso ?? ""));
  return iso && !Number.isNaN(d.getTime()) ? d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" }) : "";
}

/** Server errors arrive as `403: {"detail": ...}`. Say what happened instead. */
export function explain(e: unknown): string {
  const raw = e instanceof Error ? e.message : String(e);
  const m = raw.match(/^(\d{3}): ([\s\S]*)$/);
  if (!m) return /fetch|network/i.test(raw) ? "Can’t reach the company right now." : raw;
  let detail: unknown = "";
  try { detail = JSON.parse(m[2]).detail; } catch { /* not JSON */ }
  if (m[1] === "401") return "This phone was signed out. Connect it again.";
  if (m[1] === "403" && (typeof detail !== "string" || /scope/i.test(detail))) return "This phone can look but not change this.";
  if (Array.isArray(detail)) return detail.map((x) => (x as { msg?: string }).msg || "").join(". ");
  return typeof detail === "string" && detail ? detail : "That didn’t work. Try again.";
}
