import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import type {
  ApiClient,
  ModelAssignmentsResponse,
  ModelProfileItem,
  ModelRoleAssignmentRow,
  ProviderPreset,
} from "./api/client";

type AgentRoutingPanelProps = {
  api: ApiClient;
  canAssign: boolean;
  onMutated?: () => Promise<void>;
};

const DEFAULT_CAPS = [
  "text",
  "code_review",
  "code_generation",
  "reasoning",
  "tool_use",
  "vision",
  "planning",
  "image_generation",
];
const DEFAULT_DATA = ["public", "internal", "restricted"];

export function AgentRoutingPanel({ api, canAssign, onMutated }: AgentRoutingPanelProps) {
  const [profiles, setProfiles] = useState<ModelProfileItem[]>([]);
  const [activeKeys, setActiveKeys] = useState<
    { name: string; label: string; provider: string; source: string; masked: string }[]
  >([]);
  const [presets, setPresets] = useState<ProviderPreset[]>([]);
  const [providers, setProviders] = useState<string[]>([]);
  const [capsCatalog, setCapsCatalog] = useState<string[]>(DEFAULT_CAPS);
  const [dataCatalog, setDataCatalog] = useState<string[]>(DEFAULT_DATA);
  const [assignments, setAssignments] = useState<ModelAssignmentsResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [probeMsgs, setProbeMsgs] = useState<Record<string, string>>({});

  // Profile editor state
  const [profId, setProfId] = useState("");
  const [profLabel, setProfLabel] = useState("");
  const [profProvider, setProfProvider] = useState("openai");
  const [profModel, setProfModel] = useState("");
  const [profBaseUrl, setProfBaseUrl] = useState("");
  const [profCredRef, setProfCredRef] = useState("");
  const [profCents, setProfCents] = useState("");
  const [profMaxTokens, setProfMaxTokens] = useState("");
  const [profThinking, setProfThinking] = useState("medium");
  const [profTokenBudget, setProfTokenBudget] = useState("");
  const [profSpendLimitUsd, setProfSpendLimitUsd] = useState("");
  const [limitDrafts, setLimitDrafts] = useState<Record<string, string>>({});
  const [profHeaders, setProfHeaders] = useState("");
  const [profNotes, setProfNotes] = useState("");
  const [profEnabled, setProfEnabled] = useState(true);
  const [profCaps, setProfCaps] = useState<string[]>(["text", "code_review"]);
  const [profData, setProfData] = useState<string[]>(["public"]);

  // Role matrix filter + per-row draft selection
  const [roleFilter, setRoleFilter] = useState<string>("all");
  const [roleSearch, setRoleSearch] = useState("");
  const [rowDraft, setRowDraft] = useState<Record<string, string>>({});
  const [rowMsg, setRowMsg] = useState<Record<string, string>>({});

  // Custom scope pin
  const [customKind, setCustomKind] = useState("position");
  const [customScopeId, setCustomScopeId] = useState("");
  const [customProfileId, setCustomProfileId] = useState("");
  const [customMsg, setCustomMsg] = useState<string | null>(null);

  // Routing simulator
  const [simDept, setSimDept] = useState("");
  const [simPos, setSimPos] = useState("");
  const [simCap, setSimCap] = useState("text");
  const [simClass, setSimClass] = useState("public");
  const [simOut, setSimOut] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setBusy(true);
    try {
      const [mp, ma] = await Promise.all([
        api.modelProfiles(),
        api.modelAssignments(),
      ]);
      setProfiles(mp.profiles || []);
      setActiveKeys(mp.active_keys || []);
      setPresets(mp.presets || []);
      setProviders(mp.providers || []);
      if (mp.capabilities_catalog?.length) setCapsCatalog(mp.capabilities_catalog);
      if (mp.data_classifications?.length) setDataCatalog(mp.data_classifications);
      setAssignments(ma);
    } catch (e) {
      setStatusMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }, [api]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  function applyPreset(preset: ProviderPreset) {
    setProfId(preset.id);
    setProfLabel(preset.label);
    setProfProvider(preset.provider);
    setProfModel(preset.model);
    setProfBaseUrl(preset.base_url || "");
    setProfCredRef(preset.credential_ref || "");
    setProfCents(String(preset.cents_per_1k_tokens ?? 0));
    setProfMaxTokens("");
    setProfThinking(preset.thinking_level || "off");
    setProfTokenBudget("");
    setProfSpendLimitUsd("");
    setProfHeaders("");
    setProfNotes("");
    setProfEnabled(true);
    setProfCaps([...(preset.capabilities || ["text"])]);
    setProfData([...(preset.allowed_data || ["public"])]);
    setStatusMsg(`Loaded preset "${preset.label}" into editor.`);
  }

  function editProfile(p: ModelProfileItem) {
    const b = p.body;
    setProfId(p.id);
    setProfLabel(b.label || "");
    setProfProvider(b.provider || "openai");
    setProfModel(b.model || "");
    setProfBaseUrl(b.base_url || "");
    setProfCredRef(b.credential_ref || "");
    setProfCents(b.cents_per_1k_tokens != null ? String(b.cents_per_1k_tokens) : "");
    setProfMaxTokens(b.max_tokens != null ? String(b.max_tokens) : "");
    setProfThinking(p.thinking_level || b.thinking_level || "off");
    setProfTokenBudget(p.token_budget ? String(p.token_budget) : "");
    setProfSpendLimitUsd(p.spend_limit_usd != null ? String(p.spend_limit_usd) : "");
    setProfHeaders(b.headers ? JSON.stringify(b.headers) : "");
    setProfNotes(b.notes || "");
    setProfEnabled(p.enabled);
    setProfCaps([...(b.capabilities || ["text"])]);
    setProfData([...(b.allowed_data || ["public"])]);
    setStatusMsg(`Editing profile "${p.id}".`);
  }

  function toggleItem(list: string[], val: string, setter: (v: string[]) => void) {
    if (list.includes(val)) setter(list.filter((x) => x !== val));
    else setter([...list, val]);
  }

  async function saveProfile(ev: FormEvent) {
    ev.preventDefault();
    setStatusMsg("Saving…");
    try {
      const payload: Record<string, unknown> = {
        id: profId.trim(),
        label: profLabel.trim(),
        provider: profProvider.trim(),
        model: profModel.trim(),
        base_url: profBaseUrl.trim(),
        credential_ref: profCredRef.trim() || null,
        thinking_level: profThinking,
        enabled: profEnabled,
        capabilities: profCaps,
        allowed_data: profData,
        notes: profNotes.trim(),
      };
      if (profCents.trim() !== "") payload.cents_per_1k_tokens = Number(profCents);
      if (profMaxTokens.trim() !== "") payload.max_tokens = Number(profMaxTokens);
      if (profTokenBudget.trim() !== "") payload.token_budget = Number(profTokenBudget);
      if (profSpendLimitUsd.trim() !== "") payload.spend_limit_usd = profSpendLimitUsd.trim();
      if (profHeaders.trim()) payload.headers = JSON.parse(profHeaders);
      await api.upsertModelProfile(payload);
      setStatusMsg(`Saved agent API "${profId.trim()}".`);
      await loadAll();
      if (onMutated) await onMutated();
    } catch (e) {
      setStatusMsg(`Save failed: ${e instanceof Error ? e.message : String(e)}`);
    }
  }

  async function seedDefaults() {
    setStatusMsg("Seeding starter profiles…");
    try {
      const res = await api.seedModelProfiles();
      setStatusMsg(`Seeded ${res.result?.created ?? 0} starter profile(s).`);
      await loadAll();
      if (onMutated) await onMutated();
    } catch (e) {
      setStatusMsg(`Seed failed: ${e instanceof Error ? e.message : String(e)}`);
    }
  }

  async function toggleEnabled(p: ModelProfileItem) {
    try {
      await api.toggleModelProfile(p.id, !p.enabled);
      await loadAll();
      if (onMutated) await onMutated();
    } catch (e) {
      setProbeMsgs((prev) => ({ ...prev, [p.id]: e instanceof Error ? e.message : String(e) }));
    }
  }

  async function probeProfile(p: ModelProfileItem) {
    setProbeMsgs((prev) => ({ ...prev, [p.id]: "Checking…" }));
    try {
      const res = await api.probeModelProfile(p.id, true);
      setProbeMsgs((prev) => ({
        ...prev,
        [p.id]: `${res.ready ? "READY" : "NOT READY"}: ${res.detail || ""}`,
      }));
    } catch (e) {
      setProbeMsgs((prev) => ({ ...prev, [p.id]: e instanceof Error ? e.message : String(e) }));
    }
  }

  async function deleteProfile(p: ModelProfileItem) {
    if (!window.confirm(`Delete agent API profile "${p.id}"?`)) return;
    try {
      await api.deleteModelProfile(p.id);
      await loadAll();
      if (onMutated) await onMutated();
    } catch (e) {
      setProbeMsgs((prev) => ({ ...prev, [p.id]: `Delete blocked: ${e instanceof Error ? e.message : String(e)}` }));
    }
  }

  async function assignRole(row: ModelRoleAssignmentRow) {
    const key = `${row.scope_kind}:${row.scope_id}`;
    const chosen = rowDraft[key] ?? row.direct_profile_id ?? row.effective_profile_id ?? "";
    if (!chosen) {
      setRowMsg((prev) => ({ ...prev, [key]: "Select an agent API first." }));
      return;
    }
    setRowMsg((prev) => ({ ...prev, [key]: "Assigning…" }));
    try {
      await api.assignModel(row.scope_kind, row.scope_id, chosen);
      setRowMsg((prev) => ({ ...prev, [key]: `Assigned ${chosen}.` }));
      await loadAll();
      if (onMutated) await onMutated();
    } catch (e) {
      setRowMsg((prev) => ({ ...prev, [key]: e instanceof Error ? e.message : String(e) }));
    }
  }

  async function clearRole(row: ModelRoleAssignmentRow) {
    const key = `${row.scope_kind}:${row.scope_id}`;
    setRowMsg((prev) => ({ ...prev, [key]: "Clearing…" }));
    try {
      await api.clearModelAssignment(row.scope_kind, row.scope_id);
      setRowMsg((prev) => ({ ...prev, [key]: "Cleared pin (inheriting parent)." }));
      await loadAll();
      if (onMutated) await onMutated();
    } catch (e) {
      setRowMsg((prev) => ({ ...prev, [key]: e instanceof Error ? e.message : String(e) }));
    }
  }

  async function submitCustomAssign(ev: FormEvent) {
    ev.preventDefault();
    setCustomMsg("Assigning…");
    try {
      await api.assignModel(customKind, customScopeId.trim(), customProfileId);
      setCustomMsg(`Assigned ${customProfileId} → ${customKind}:${customScopeId.trim()}.`);
      setCustomScopeId("");
      await loadAll();
      if (onMutated) await onMutated();
    } catch (e) {
      setCustomMsg(e instanceof Error ? e.message : String(e));
    }
  }

  async function runRoutingSim(ev: FormEvent) {
    ev.preventDefault();
    setSimOut("Resolving…");
    try {
      const res = await api.resolveModelRouting({
        department_id: simDept || undefined,
        position_id: simPos || undefined,
        capability: simCap,
        classification: simClass,
      });
      setSimOut(
        `Resolved → ${res.profile_id} (${res.provider} / ${res.model}, source: ${res.benchmark_source || "order"}, key: ${
          res.credential_ref ? (res.credential_configured ? `${res.credential_ref} configured` : `${res.credential_ref} MISSING`) : "none"
        })`,
      );
    } catch (e) {
      setSimOut(`No eligible route: ${e instanceof Error ? e.message : String(e)}`);
    }
  }

  async function runAutoAssign(overwriteExisting: boolean) {
    setStatusMsg("Detecting active API keys and assigning roles…");
    try {
      const res = await api.autoAssignModelRouting(overwriteExisting);
      const out = res.result;
      setStatusMsg(out.detail || (out.ok ? "Roles auto-assigned." : "No active API keys detected."));
      await loadAll();
      if (onMutated) await onMutated();
    } catch (e) {
      setStatusMsg(`Auto-assign failed: ${e instanceof Error ? e.message : String(e)}`);
    }
  }

  const roles = assignments?.roles || [];
  const filteredRoles = useMemo(() => {
    const q = roleSearch.trim().toLowerCase();
    return roles.filter((r) => {
      if (roleFilter !== "all" && r.scope_kind !== roleFilter) return false;
      if (!q) return true;
      const hay = [r.label, r.scope_kind, r.scope_id, r.department_name, r.effective_profile_id, r.direct_profile_id]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return hay.includes(q);
    });
  }, [roles, roleFilter, roleSearch]);

  const departments = useMemo(() => roles.filter((r) => r.scope_kind === "department"), [roles]);
  const positions = useMemo(() => roles.filter((r) => r.scope_kind === "position"), [roles]);

  return (
    <div className="agent-routing-panel">
      <div className="card">
        <h2>Agent APIs &amp; provider presets</h2>
        <p className="muted">
          Add any LLM or custom agent API (OpenAI, Anthropic, Gemini, OpenRouter, Groq, DeepSeek, Mistral, Ollama, LM Studio, vLLM, or custom HTTPS/loopback). API keys stay in host environment variables only.
        </p>
        {!canAssign && (
          <p className="muted notice">
            This pairing cannot edit agent APIs or assign roles: it needs the model.assign scope.
          </p>
        )}

        <div className="subcard" style={{ marginBottom: "0.85rem" }}>
          <strong>Active API keys detected</strong>
          <div className="chip-row" style={{ marginTop: "0.35rem", marginBottom: "0.5rem" }}>
            {activeKeys.length ? (
              activeKeys.map((k) => (
                <span key={k.name} className="pill ok">
                  ✓ {k.name} ({k.masked || "set"}) · {k.source === "vault" ? "API Manager" : "env"}
                </span>
              ))
            ) : (
              <span className="pill warn">No active keys yet — add one in FS-Corporation API Manager</span>
            )}
          </div>
          <div className="chip-row">
            <button
              type="button"
              className="chip active"
              disabled={!canAssign || busy}
              onClick={() => void runAutoAssign(false)}
            >
              Auto-assign roles from active keys
            </button>
            <button
              type="button"
              className="chip"
              disabled={!canAssign || busy}
              onClick={() => void runAutoAssign(true)}
            >
              Re-assign all (overwrite)
            </button>
            <button type="button" className="chip" disabled={busy} onClick={() => void loadAll()}>
              Refresh keys
            </button>
          </div>
        </div>

        <div className="chip-row" style={{ marginBottom: "0.75rem" }}>
          {presets.map((preset) => (
            <button
              key={preset.id}
              type="button"
              className="chip"
              onClick={() => applyPreset(preset)}
            >
              {preset.label}
            </button>
          ))}
        </div>

        <form onSubmit={saveProfile}>
          <label htmlFor="comp-prof-id">Profile ID</label>
          <input
            id="comp-prof-id"
            value={profId}
            onChange={(e) => setProfId(e.target.value)}
            placeholder="e.g. claude-architect"
            required
            disabled={!canAssign}
          />
          <label htmlFor="comp-prof-label">Display label (optional)</label>
          <input
            id="comp-prof-label"
            value={profLabel}
            onChange={(e) => setProfLabel(e.target.value)}
            placeholder="Claude Sonnet 4"
            disabled={!canAssign}
          />
          <label htmlFor="comp-prof-provider">Provider protocol</label>
          <select
            id="comp-prof-provider"
            value={profProvider}
            onChange={(e) => setProfProvider(e.target.value)}
            disabled={!canAssign}
          >
            {(providers.length ? providers : ["openai", "anthropic", "gemini", "openrouter", "groq", "deepseek", "mistral", "ollama", "lmstudio", "vllm", "openai-compatible", "custom-agent", "mock"]).map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
          <label htmlFor="comp-prof-model">Model ID</label>
          <input
            id="comp-prof-model"
            value={profModel}
            onChange={(e) => setProfModel(e.target.value)}
            placeholder="gpt-4o, claude-sonnet-4-20250514, gemini-2.5-pro"
            required
            disabled={!canAssign}
          />
          <label htmlFor="comp-prof-base-url">API Base URL (optional; HTTPS or loopback HTTP)</label>
          <input
            id="comp-prof-base-url"
            value={profBaseUrl}
            onChange={(e) => setProfBaseUrl(e.target.value)}
            placeholder="https://api.openai.com/v1 or http://127.0.0.1:11434/v1"
            disabled={!canAssign}
          />
          <label htmlFor="comp-prof-cred-ref">Credential env var name (never raw key)</label>
          <input
            id="comp-prof-cred-ref"
            value={profCredRef}
            onChange={(e) => setProfCredRef(e.target.value)}
            placeholder="OPENAI_API_KEY (leave blank for keyless local/mock)"
            disabled={!canAssign}
          />
          <label htmlFor="comp-prof-cents">Rate (USD cents / 1k tokens, optional)</label>
          <input
            id="comp-prof-cents"
            type="number"
            min={0}
            value={profCents}
            onChange={(e) => setProfCents(e.target.value)}
            disabled={!canAssign}
          />
          <label htmlFor="comp-prof-max-tokens">Max tokens (optional)</label>
          <input
            id="comp-prof-max-tokens"
            type="number"
            min={1}
            max={131072}
            value={profMaxTokens}
            onChange={(e) => setProfMaxTokens(e.target.value)}
            disabled={!canAssign}
          />
          <label htmlFor="comp-prof-thinking">Thinking level</label>
          <select
            id="comp-prof-thinking"
            value={profThinking}
            onChange={(e) => setProfThinking(e.target.value)}
            disabled={!canAssign}
          >
            {(["off", "low", "medium", "high", "max"] as const).map((lvl) => (
              <option key={lvl} value={lvl}>{lvl}</option>
            ))}
          </select>
          <label htmlFor="comp-prof-spend-limit">Dollar usage limit ($ USD, blank = unlimited)</label>
          <input
            id="comp-prof-spend-limit"
            type="number"
            min={0}
            step="0.50"
            placeholder="e.g. 25.00"
            value={profSpendLimitUsd}
            onChange={(e) => setProfSpendLimitUsd(e.target.value)}
            disabled={!canAssign}
          />
          <label htmlFor="comp-prof-token-budget">Token budget (0 = unlimited)</label>
          <input
            id="comp-prof-token-budget"
            type="number"
            min={0}
            value={profTokenBudget}
            onChange={(e) => setProfTokenBudget(e.target.value)}
            disabled={!canAssign}
          />
          <label>Capabilities</label>
          <div className="chip-row" style={{ marginBottom: "0.5rem" }}>
            {capsCatalog.map((cap) => (
              <button
                key={cap}
                type="button"
                className={`chip ${profCaps.includes(cap) ? "primary" : ""}`}
                disabled={!canAssign}
                onClick={() => toggleItem(profCaps, cap, setProfCaps)}
              >
                {cap}
              </button>
            ))}
          </div>
          <label>Allowed data classifications</label>
          <div className="chip-row" style={{ marginBottom: "0.5rem" }}>
            {dataCatalog.map((cls) => (
              <button
                key={cls}
                type="button"
                className={`chip ${profData.includes(cls) ? "primary" : ""}`}
                disabled={!canAssign}
                onClick={() => toggleItem(profData, cls, setProfData)}
              >
                {cls}
              </button>
            ))}
          </div>
          <label htmlFor="comp-prof-headers">Extra non-secret headers JSON (optional)</label>
          <input
            id="comp-prof-headers"
            value={profHeaders}
            onChange={(e) => setProfHeaders(e.target.value)}
            placeholder='{"X-Title":"FS-Corporation"}'
            disabled={!canAssign}
          />
          <label htmlFor="comp-prof-notes">Notes (optional)</label>
          <input
            id="comp-prof-notes"
            value={profNotes}
            onChange={(e) => setProfNotes(e.target.value)}
            disabled={!canAssign}
          />
          <div className="actions">
            <label style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
              <input
                type="checkbox"
                checked={profEnabled}
                onChange={(e) => setProfEnabled(e.target.checked)}
                disabled={!canAssign}
              />
              Enabled
            </label>
            <button type="submit" className="primary" disabled={!canAssign}>Save agent API</button>
            <button type="button" disabled={!canAssign} onClick={() => void seedDefaults()}>Seed starter profiles</button>
          </div>
          {statusMsg && <p className="muted">{statusMsg}</p>}
        </form>

        <h3 style={{ marginTop: "1rem" }}>Configured agent APIs ({profiles.length})</h3>
        {busy && !profiles.length && <p className="muted">Loading agent APIs…</p>}
        {profiles.map((p) => (
          <div key={p.id} className="nested-card" style={{ marginBottom: "0.6rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem", flexWrap: "wrap" }}>
              <strong>{p.id}{p.body.label ? ` — ${p.body.label}` : ""}</strong>
              <span className={p.enabled ? "badge-active" : "badge-dormant"}>
                {p.enabled ? "enabled" : "disabled"}
              </span>
            </div>
            <div className="muted">
              {p.body.provider} · {p.body.model} · thinking: <strong>{p.thinking_level || p.body.thinking_level || "off"}</strong>
              {p.spend_limit_usd ? ` · limit: $${p.spend_limit_usd.toFixed(2)}` : " · limit: unlimited"}
              {p.token_budget ? ` · budget: ${p.token_budget.toLocaleString()} tok` : ""}
              {p.body.base_url ? ` · ${p.body.base_url}` : ""}
            </div>
            <div className="actions" style={{ alignItems: "center", marginTop: "0.35rem" }}>
              <input
                type="number"
                min={0}
                step="0.50"
                aria-label={`Dollar limit for ${p.id}`}
                placeholder="$ USD limit (blank = ∞)"
                value={limitDrafts[p.id] ?? (p.spend_limit_usd != null ? String(p.spend_limit_usd) : "")}
                disabled={!canAssign}
                onChange={(e) => setLimitDrafts((prev) => ({ ...prev, [p.id]: e.target.value }))}
                style={{ width: "9.5rem", margin: 0 }}
              />
              <button
                type="button"
                disabled={!canAssign || busy}
                onClick={async () => {
                  setBusy(true);
                  try {
                    const val = (limitDrafts[p.id] ?? (p.spend_limit_usd != null ? String(p.spend_limit_usd) : "")).trim();
                    await api.setModelSpendLimit(p.id, val === "" ? 0 : val);
                    setStatusMsg(`Updated dollar limit for ${p.id} → ${val ? `$${Number(val).toFixed(2)}` : "unlimited"}.`);
                    await loadAll();
                    if (onMutated) await onMutated();
                  } catch (e) {
                    setStatusMsg(`Limit update failed: ${e instanceof Error ? e.message : String(e)}`);
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                Save $ Limit
              </button>
            </div>
            <div className="muted">
              Key: {p.credential_ref ? `${p.credential_ref} (${p.credential_configured ? "configured" : "missing"})` : (p.body.provider === "mock" ? "offline mock" : "keyless local")}
              {" · "}Data: {(p.body.allowed_data || []).join(", ")}
            </div>
            <div className="actions">
              <button type="button" onClick={() => editProfile(p)}>Edit</button>
              <button type="button" disabled={!canAssign} onClick={() => void toggleEnabled(p)}>
                {p.enabled ? "Disable" : "Enable"}
              </button>
              <button type="button" onClick={() => void probeProfile(p)}>Check readiness</button>
              <button type="button" disabled={!canAssign} onClick={() => void deleteProfile(p)}>Delete</button>
            </div>
            {probeMsgs[p.id] && <p className="muted" style={{ marginTop: "0.35rem" }}>{probeMsgs[p.id]}</p>}
          </div>
        ))}
      </div>

      <div className="card">
        <h2>Assign any agent API to any role</h2>
        <p className="muted">
          Pin any configured agent API directly to the Company Default, any Department, any Position/Role, or any Hired Employee. Unpinned roles inherit from their department or company default.
        </p>
        <div className="chip-row" style={{ marginBottom: "0.55rem" }}>
          {(["all", "company", "department", "position", "employee"] as const).map((k) => (
            <button
              key={k}
              type="button"
              className={`chip ${roleFilter === k ? "primary" : ""}`}
              onClick={() => setRoleFilter(k)}
            >
              {k === "all" ? "All roles" : k === "company" ? "Company" : k === "department" ? "Departments" : k === "position" ? "Positions" : "Staff"}
            </button>
          ))}
        </div>
        <input
          value={roleSearch}
          onChange={(e) => setRoleSearch(e.target.value)}
          placeholder="Filter by role, department, or agent API…"
          style={{ marginBottom: "0.65rem" }}
        />

        {filteredRoles.map((row) => {
          const key = `${row.scope_kind}:${row.scope_id}`;
          const draftVal = rowDraft[key] ?? row.direct_profile_id ?? row.effective_profile_id ?? "";
          return (
            <div key={key} className="nested-card" style={{ marginBottom: "0.55rem" }}>
              <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem", flexWrap: "wrap" }}>
                <strong>{row.label}</strong>
                <span className="tag tag-proposal">{row.scope_kind}</span>
              </div>
              <div className="muted">
                {row.department_name || "General"} · id: {row.scope_id}
              </div>
              <div className="muted" style={{ margin: "0.25rem 0 0.4rem" }}>
                Effective:{" "}
                <strong>{row.effective_profile_id || "unassigned"}</strong>
                {row.effective_profile_id
                  ? ` (${row.direct_profile_id === row.effective_profile_id ? "direct pin" : `inherited from ${row.inherited_from}`})`
                  : ""}
              </div>
              <div className="actions">
                <select
                  aria-label={`Agent API for ${row.label}`}
                  value={draftVal}
                  disabled={!canAssign}
                  onChange={(e) => setRowDraft((prev) => ({ ...prev, [key]: e.target.value }))}
                >
                  <option value="">-- Select Agent API --</option>
                  {profiles.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.id} ({p.body.provider}: {p.body.model}){p.enabled ? "" : " [disabled]"}
                    </option>
                  ))}
                </select>
                <button type="button" className="primary" disabled={!canAssign} onClick={() => void assignRole(row)}>
                  Assign
                </button>
                {row.direct_profile_id && (
                  <button type="button" disabled={!canAssign} onClick={() => void clearRole(row)}>
                    Clear pin
                  </button>
                )}
              </div>
              {rowMsg[key] && <p className="muted">{rowMsg[key]}</p>}
            </div>
          );
        })}

        <form onSubmit={submitCustomAssign} style={{ marginTop: "0.85rem" }}>
          <h3>Pin custom role, employee, or task</h3>
          <label htmlFor="comp-custom-kind">Scope kind</label>
          <select id="comp-custom-kind" value={customKind} onChange={(e) => setCustomKind(e.target.value)} disabled={!canAssign}>
            <option value="position">position</option>
            <option value="department">department</option>
            <option value="employee">employee</option>
            <option value="task">task</option>
            <option value="company">company</option>
          </select>
          <label htmlFor="comp-custom-scope">Scope / Role ID</label>
          <input
            id="comp-custom-scope"
            value={customScopeId}
            onChange={(e) => setCustomScopeId(e.target.value)}
            placeholder="e.g. engineering-developer or default"
            required
            disabled={!canAssign}
          />
          <label htmlFor="comp-custom-profile">Agent API profile</label>
          <select
            id="comp-custom-profile"
            value={customProfileId}
            onChange={(e) => setCustomProfileId(e.target.value)}
            required
            disabled={!canAssign}
          >
            <option value="">-- Select Agent API --</option>
            {profiles.map((p) => (
              <option key={p.id} value={p.id}>{p.id} ({p.body.provider}: {p.body.model})</option>
            ))}
          </select>
          <div className="actions">
            <button type="submit" disabled={!canAssign}>Assign to scope</button>
          </div>
          {customMsg && <p className="muted">{customMsg}</p>}
        </form>

        <form onSubmit={runRoutingSim} style={{ marginTop: "0.85rem" }}>
          <h3>Test effective role routing</h3>
          <label htmlFor="comp-sim-dept">Department</label>
          <select id="comp-sim-dept" value={simDept} onChange={(e) => setSimDept(e.target.value)}>
            <option value="">(none)</option>
            {departments.map((d) => (
              <option key={d.scope_id} value={d.scope_id}>{d.department_name} ({d.scope_id})</option>
            ))}
          </select>
          <label htmlFor="comp-sim-pos">Position / Role</label>
          <select id="comp-sim-pos" value={simPos} onChange={(e) => setSimPos(e.target.value)}>
            <option value="">(department default)</option>
            {positions.map((p) => (
              <option key={p.scope_id} value={p.scope_id}>{p.label} [{p.department_name}]</option>
            ))}
          </select>
          <label htmlFor="comp-sim-cap">Capability</label>
          <select id="comp-sim-cap" value={simCap} onChange={(e) => setSimCap(e.target.value)}>
            {capsCatalog.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <label htmlFor="comp-sim-class">Data classification</label>
          <select id="comp-sim-class" value={simClass} onChange={(e) => setSimClass(e.target.value)}>
            {dataCatalog.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <div className="actions">
            <button type="submit">Resolve route</button>
          </div>
          {simOut && <p className="muted">{simOut}</p>}
        </form>
      </div>
    </div>
  );
}
