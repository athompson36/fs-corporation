export type Settings = {
  baseUrl: string;
  token: string;
  access_level?: string;
  label?: string;
  scopes?: string[];
};

const SETTINGS_KEY = "fs-corp-companion-settings";

/** Build-time default; empty string means same-origin (relative URLs). */
export function defaultApiBase(): string {
  const env = import.meta.env.VITE_API_BASE;
  if (typeof env === "string") return env;
  if (import.meta.env.PROD && typeof window !== "undefined") {
    return "";
  }
  return "http://127.0.0.1:8000";
}

export function loadSettings(): Settings {
  try {
    const raw = localStorage.getItem(SETTINGS_KEY);
    if (raw) return JSON.parse(raw);
  } catch {
    /* ignore */
  }
  return { baseUrl: defaultApiBase(), token: "" };
}

export function saveSettings(s: Settings) {
  localStorage.setItem(SETTINGS_KEY, JSON.stringify(s));
}

export const FSTECH_COOKIE_SENTINEL = "__fstech_cookie__";

export type AuthModeInfo = {
  fstech_auth_enabled: boolean;
  fstech_public_url?: string;
  authenticated: boolean;
  auth_provider?: string | null;
  principal_id?: string | null;
  access_level?: string | null;
  scopes?: string[];
  user?: {
    id?: string;
    username?: string;
    display_name?: string;
    role?: string;
    effective_role?: string;
    label?: string;
  } | null;
  denied_reason?: string | null;
};

export async function fetchAuthMode(baseUrl: string): Promise<AuthModeInfo | null> {
  try {
    const base = (baseUrl || "").replace(/\/$/, "");
    const r = await fetch(`${base}/api/v1/auth/mode`, { credentials: "same-origin" });
    if (!r.ok) return null;
    return (await r.json()) as AuthModeInfo;
  } catch {
    return null;
  }
}

export async function fsTechLogin(
  baseUrl: string,
  identifier: string,
  password: string,
): Promise<{ ok: boolean; access_level?: string; scopes?: string[]; user?: AuthModeInfo["user"] }> {
  const base = (baseUrl || "").replace(/\/$/, "");
  const r = await fetch(`${base}/api/v1/auth/fstech-login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    body: JSON.stringify({ identifier, password }),
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    throw new Error(data?.detail || data?.error || `Sign-in failed (${r.status})`);
  }
  return data;
}

export async function fsTechLogout(baseUrl: string): Promise<void> {
  const base = (baseUrl || "").replace(/\/$/, "");
  try {
    await fetch(`${base}/api/v1/auth/fstech-logout`, {
      method: "POST",
      credentials: "same-origin",
    });
  } catch {
    /* ignore */
  }
}

function headers(token: string, idempotency?: string): HeadersInit {
  const h: Record<string, string> = {};
  if (token && token !== FSTECH_COOKIE_SENTINEL) {
    h.Authorization = `Bearer ${token}`;
  }
  if (idempotency) h["Idempotency-Key"] = idempotency;
  return h;
}

let activeSpriteSettings: Settings | null = null;
const spriteBlobCache = new Map<string, Promise<string | null>>();

export function resolveSpriteBlobUrl(
  customImage: CustomSpriteImageMeta | null | undefined,
): Promise<string | null> {
  if (!customImage?.url) return Promise.resolve(null);
  const raw = customImage.url;
  if (/^(blob:|data:)/.test(raw)) return Promise.resolve(raw);
  const base = (activeSpriteSettings?.baseUrl || "").replace(/\/$/, "");
  const fullUrl = base && raw.startsWith("/") ? `${base}${raw}` : raw;
  const cacheKey = `${fullUrl}#${customImage.sha256 || ""}`;
  const existing = spriteBlobCache.get(cacheKey);
  if (existing) return existing;
  const req = fetch(fullUrl, {
    headers: headers(activeSpriteSettings?.token || ""),
    credentials: "same-origin",
  })
    .then((r) => (r.ok ? r.blob() : null))
    .then((blob) => (blob ? URL.createObjectURL(blob) : null))
    .catch(() => null);
  spriteBlobCache.set(cacheKey, req);
  req.then((val) => {
    if (!val) spriteBlobCache.delete(cacheKey);
  });
  return req;
}

export class ApiClient {
  constructor(private settings: Settings) {
    activeSpriteSettings = settings;
  }

  private url(path: string) {
    const base = this.settings.baseUrl.replace(/\/$/, "");
    if (!base) return path;
    return `${base}${path}`;
  }

  async get<T>(path: string): Promise<T> {
    const r = await fetch(this.url(path), {
      headers: headers(this.settings.token),
      credentials: "same-origin",
    });
    if (!r.ok) throw new Error(`${r.status}: ${await r.text()}`);
    return r.json();
  }

  async post<T>(path: string, payload: object, idempotency?: string): Promise<T> {
    const r = await fetch(this.url(path), {
      method: "POST",
      headers: { ...headers(this.settings.token, idempotency), "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify({ payload }),
    });
    if (!r.ok) throw new Error(`${r.status}: ${await r.text()}`);
    return r.json();
  }

  async patch<T>(path: string, payload: object, idempotency?: string): Promise<T> {
    const r = await fetch(this.url(path), {
      method: "PATCH",
      headers: { ...headers(this.settings.token, idempotency), "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify({ payload }),
    });
    if (!r.ok) throw new Error(`${r.status}: ${await r.text()}`);
    return r.json();
  }

  async delete<T>(path: string, idempotency?: string): Promise<T> {
    const r = await fetch(this.url(path), {
      method: "DELETE",
      headers: headers(this.settings.token, idempotency),
      credentials: "same-origin",
    });
    if (!r.ok) throw new Error(`${r.status}: ${await r.text()}`);
    const text = await r.text();
    return (text ? JSON.parse(text) : {}) as T;
  }

  dashboard() {
    return this.get<Record<string, unknown>>("/api/v1/dashboard");
  }

  projects() {
    return this.get<{ projects: Record<string, unknown>[] }>("/api/v1/projects");
  }

  localRepos() {
    return this.get<{
      root: string;
      present: boolean;
      candidates: {
        id: string;
        path: string;
        has_git: boolean;
        remote_url: string | null;
        enrolled: boolean;
      }[];
    }>("/api/v1/local-repos");
  }

  health() {
    return this.get<{ ok: boolean; version?: string; db?: string }>("/api/v1/health");
  }

  session() {
    return this.get<SessionInfo>("/api/v1/session");
  }

  workersStatus() {
    return this.get<Record<string, unknown>>("/api/v1/workers/status");
  }

  workerBlueprintTemplate() {
    return this.get<{
      format_version: number;
      filename: string;
      markdown: string;
      departments: { id: string; name: string; head_title: string; status: string }[];
    }>("/api/v1/workers/blueprint/template");
  }

  previewCustomWorker(payload: {
    markdown: string;
    sprite_image_base64?: string;
    sprite_filename?: string;
    overrides?: Record<string, unknown>;
  }) {
    return this.post<{
      valid: boolean;
      errors: string[];
      warnings: string[];
      parsed: Record<string, unknown>;
      sprite_image_meta: CustomSpriteImageMeta | null;
      resolved: Record<string, unknown>;
    }>("/api/v1/workers/blueprint/preview", payload);
  }

  createCustomWorker(payload: {
    markdown: string;
    sprite_image_base64?: string;
    sprite_filename?: string;
    overrides?: Record<string, unknown>;
  }) {
    return this.post<{
      result?: { employee_id: string; worker_card?: WorkerCard };
      employee_id?: string;
      worker_card?: WorkerCard;
    }>("/api/v1/workers/custom", payload, `worker-custom-${Date.now()}`);
  }

  uploadWorkerSpriteImage(employeeId: string, spriteImageBase64: string, filename = "sprite.png") {
    return this.post(
      `/api/v1/workers/${encodeURIComponent(employeeId)}/sprite-image`,
      { sprite_image_base64: spriteImageBase64, filename },
      `worker-sprite-img-${employeeId}-${Date.now()}`,
    );
  }

  deleteWorkerSpriteImage(employeeId: string) {
    return this.delete(
      `/api/v1/workers/${encodeURIComponent(employeeId)}/sprite-image`,
      `worker-sprite-img-del-${employeeId}-${Date.now()}`,
    );
  }

  workerCard(employeeId: string) {
    return this.get<WorkerCard>(`/api/v1/workers/${employeeId}/card`);
  }

  setWorkerSprite(employeeId: string, sprite: Record<string, unknown>) {
    return this.post(
      `/api/v1/workers/${employeeId}/sprite`,
      sprite,
      `worker-sprite-${employeeId}-${Date.now()}`,
    );
  }

  updateWorkerProfile(employeeId: string, profile: Record<string, unknown>) {
    return this.patch(
      `/api/v1/workers/${employeeId}/profile`,
      profile,
      `worker-profile-${employeeId}-${Date.now()}`,
    );
  }

  modelStatus() {
    return this.get<Record<string, unknown>>("/api/v1/model/status");
  }

  githubStatus() {
    return this.get<Record<string, unknown>>("/api/v1/github/status");
  }

  pushStatus() {
    return this.get<Record<string, unknown>>("/api/v1/push/status");
  }

  chatdevStatus() {
    return this.get<Record<string, unknown>>("/api/v1/chatdev/status");
  }

  feeds() {
    return this.get<{ feeds: Record<string, unknown>[] }>("/api/v1/feeds");
  }

  approveFeed(id: string, url: string) {
    return this.post("/api/v1/feeds", { id, url }, `feed-approve-${id}-${Date.now()}`);
  }

  pauseFeed(sourceId: string) {
    return this.post(`/api/v1/feeds/${encodeURIComponent(sourceId)}/pause`, {}, `feed-pause-${sourceId}-${Date.now()}`);
  }

  revokeFeed(sourceId: string) {
    return this.post(`/api/v1/feeds/${encodeURIComponent(sourceId)}/revoke`, {}, `feed-revoke-${sourceId}-${Date.now()}`);
  }

  pollFeed(sourceId: string) {
    return this.post(`/api/v1/feeds/${encodeURIComponent(sourceId)}/poll`, {}, `feed-poll-${sourceId}-${Date.now()}`);
  }

  modelProfiles() {
    return this.get<ModelProfilesResponse>("/api/v1/model-profiles");
  }

  upsertModelProfile(payload: Record<string, unknown>) {
    const pid = String(payload.id || payload.profile_id || "profile");
    return this.post<{ result: { profile: ModelProfileItem } }>(
      "/api/v1/model-profiles",
      payload,
      `model-profile-save-${pid}-${Date.now()}`,
    );
  }

  toggleModelProfile(profileId: string, enabled: boolean) {
    return this.post<{ result: { profile: ModelProfileItem } }>(
      `/api/v1/model-profiles/${encodeURIComponent(profileId)}/toggle`,
      { enabled },
      `model-profile-toggle-${profileId}-${Date.now()}`,
    );
  }

  setModelThinking(profileId: string, thinkingLevel: string) {
    return this.post<{ result: { profile: ModelProfileItem } }>(
      `/api/v1/model-profiles/${encodeURIComponent(profileId)}/thinking`,
      { thinking_level: thinkingLevel },
      `model-profile-thinking-${profileId}-${Date.now()}`,
    );
  }

  setModelSpendLimit(profileId: string, spendLimitUsd: string | number | null) {
    return this.post<{ result: { profile: ModelProfileItem } }>(
      `/api/v1/model-profiles/${encodeURIComponent(profileId)}/spend-limit`,
      { spend_limit_usd: spendLimitUsd },
      `model-profile-spend-limit-${profileId}-${Date.now()}`,
    );
  }

  modelUsage(limit = 25) {
    return this.get<ModelUsageSummary>(`/api/v1/model-usage?limit=${limit}`);
  }

  deleteModelProfile(profileId: string) {
    return this.delete<{ result: { deleted: string } }>(
      `/api/v1/model-profiles/${encodeURIComponent(profileId)}`,
      `model-profile-del-${profileId}-${Date.now()}`,
    );
  }

  probeModelProfile(profileId: string, live = true) {
    return this.post<ModelProbeResult>(
      `/api/v1/model-profiles/${encodeURIComponent(profileId)}/probe`,
      { live },
    );
  }

  seedModelProfiles() {
    return this.post<{ result: { created: number; profiles: ModelProfileItem[] } }>(
      "/api/v1/model-profiles/seed-defaults",
      {},
      `model-profiles-seed-${Date.now()}`,
    );
  }

  modelAssignments() {
    return this.get<ModelAssignmentsResponse>("/api/v1/model-assignments");
  }

  assignModel(scopeKind: string, scopeId: string, profileId: string) {
    return this.post<{ result: { id: string } }>(
      "/api/v1/model-assignments",
      { scope_kind: scopeKind, scope_id: scopeId, profile_id: profileId },
      `model-assign-${scopeKind}-${scopeId}-${Date.now()}`,
    );
  }

  clearModelAssignment(scopeKind: string, scopeId: string) {
    return this.delete<{ result: { cleared: boolean } }>(
      `/api/v1/model-assignments/${encodeURIComponent(scopeKind)}/${encodeURIComponent(scopeId)}`,
      `model-clear-${scopeKind}-${scopeId}-${Date.now()}`,
    );
  }

  resolveModelRouting(params: {
    department_id?: string;
    position_id?: string;
    employee_id?: string;
    task_id?: string;
    capability?: string;
    classification?: string;
  }) {
    const q = new URLSearchParams();
    if (params.department_id) q.set("department_id", params.department_id);
    if (params.position_id) q.set("position_id", params.position_id);
    if (params.employee_id) q.set("employee_id", params.employee_id);
    if (params.task_id) q.set("task_id", params.task_id);
    if (params.capability) q.set("capability", params.capability);
    if (params.classification) q.set("classification", params.classification);
    return this.get<ModelResolveResult>(`/api/v1/model-routing/resolve?${q.toString()}`);
  }

  autoAssignModelRouting(overwriteExisting = false) {
    return this.post<{
      result: {
        ok: boolean;
        detail: string;
        primary_profile_id?: string | null;
        fast_profile_id?: string | null;
        created_profiles?: string[];
        assigned?: { scope_kind: string; scope_id: string; profile_id: string }[];
      };
    }>(
      "/api/v1/model-routing/auto-assign",
      { overwrite_existing: overwriteExisting },
      `model-auto-assign-${Date.now()}`,
    );
  }

  financeSummary() {
    return this.get<{
      billed_cost_gross_cents: number;
      billed_adjustment_cents: number;
      billed_cost_cents: number;
      revenue_cents: number;
      open_budget_period: Record<string, unknown> | null;
    }>("/api/v1/finance/summary");
  }

  financeInvoices() {
    return this.get<{ invoices: Record<string, unknown>[] }>("/api/v1/finance/invoices");
  }

  financeInvoice(invoiceId: string) {
    return this.get<Record<string, unknown>>(
      `/api/v1/finance/invoices/${encodeURIComponent(invoiceId)}`,
    );
  }

  financeBilledCosts(opts?: { includeFullyCredited?: boolean; limit?: number }) {
    const q = new URLSearchParams();
    if (opts?.includeFullyCredited) q.set("include_fully_credited", "true");
    if (opts?.limit != null) q.set("limit", String(opts.limit));
    const suffix = q.toString() ? `?${q}` : "";
    return this.get<{ billed_costs: Record<string, unknown>[] }>(
      `/api/v1/finance/billed-costs${suffix}`,
    );
  }

  createFinanceInvoice(periodStart: string, periodEnd: string) {
    return this.post(
      "/api/v1/finance/invoices",
      { period_start: periodStart, period_end: periodEnd },
      `finance-inv-${Date.now()}`,
    );
  }

  financeAdjustments() {
    return this.get<{ adjustments: Record<string, unknown>[] }>("/api/v1/finance/adjustments");
  }

  postFinanceAdjustment(payload: Record<string, unknown>) {
    return this.post("/api/v1/finance/adjustments", payload, `finance-adj-${Date.now()}`);
  }

  financeBudgetPeriods() {
    return this.get<{ periods: Record<string, unknown>[] }>("/api/v1/finance/budget-periods");
  }

  setFinanceBudgetPeriod(payload: Record<string, unknown>) {
    return this.post("/api/v1/finance/budget-periods", payload, `finance-period-${Date.now()}`);
  }

  closeFinanceBudgetPeriod(periodId: string) {
    return this.post(
      `/api/v1/finance/budget-periods/${encodeURIComponent(periodId)}/close`,
      {},
      `finance-close-${periodId}-${Date.now()}`,
    );
  }

  openFinanceBudgetPeriodNext(periodId: string) {
    return this.post(
      `/api/v1/finance/budget-periods/${encodeURIComponent(periodId)}/open-next`,
      {},
      `finance-open-next-${periodId}-${Date.now()}`,
    );
  }

  listProviderInvoices() {
    return this.get<{ provider_invoices: Record<string, unknown>[] }>(
      "/api/v1/finance/provider-invoices",
    );
  }

  getProviderInvoice(id: string) {
    return this.get<Record<string, unknown>>(
      `/api/v1/finance/provider-invoices/${encodeURIComponent(id)}`,
    );
  }

  createProviderInvoice(payload: Record<string, unknown>) {
    return this.post(
      "/api/v1/finance/provider-invoices",
      payload,
      `finance-provider-inv-${Date.now()}`,
    );
  }

  allocateProviderInvoice(id: string, payload: Record<string, unknown>) {
    return this.post(
      `/api/v1/finance/provider-invoices/${encodeURIComponent(id)}/allocations`,
      payload,
      `finance-provider-alloc-${Date.now()}`,
    );
  }

  voidProviderInvoice(id: string) {
    return this.post(
      `/api/v1/finance/provider-invoices/${encodeURIComponent(id)}/void`,
      {},
      `finance-provider-void-${Date.now()}`,
    );
  }

  importProviderInvoicesCsv(csvText: string) {
    return this.post<{ result?: { imported_count: number } }>(
      "/api/v1/finance/provider-invoices/import-csv",
      { csv_text: csvText },
      `finance-provider-csv-${Date.now()}`,
    );
  }

  spriteSets() {
    return this.get<{ sprite_sets: SpriteSetSpec[] }>("/api/v1/sprite-sets");
  }

  roomDetail(roomId: string) {
    return this.get<RoomDetailResponse>(
      `/api/v1/headquarters/rooms/${encodeURIComponent(roomId)}`,
    );
  }

  runConsultantReview(triggerKind = "manual") {
    return this.post(
      "/api/v1/consultant/reviews/run",
      { trigger_kind: triggerKind },
      `consultant-review-${Date.now()}`,
    );
  }

  workerHosts() {
    return this.get<{ hosts: Record<string, unknown>[] }>("/api/v1/worker-hosts");
  }

  createWorkerHost(label: string, baseUrl: string) {
    return this.post<{
      result: {
        id: string;
        label: string;
        base_url: string;
        token: string;
        enabled?: boolean;
        state?: string;
      };
    }>(
      "/api/v1/worker-hosts",
      { label, base_url: baseUrl },
      `worker-host-create-${Date.now()}`,
    );
  }

  enableWorkerHost(hostId: string) {
    return this.post(
      `/api/v1/worker-hosts/${encodeURIComponent(hostId)}/enable`,
      {},
      `worker-host-enable-${hostId}-${Date.now()}`,
    );
  }

  disableWorkerHost(hostId: string) {
    return this.post(
      `/api/v1/worker-hosts/${encodeURIComponent(hostId)}/disable`,
      {},
      `worker-host-disable-${hostId}-${Date.now()}`,
    );
  }

  deleteWorkerHost(hostId: string) {
    return this.delete(
      `/api/v1/worker-hosts/${encodeURIComponent(hostId)}`,
      `worker-host-delete-${hostId}-${Date.now()}`,
    );
  }

  slos() {
    return this.get<Record<string, unknown>>("/api/v1/slos");
  }

  project(id: string) {
    return this.get<Record<string, unknown>>(`/api/v1/projects/${id}`);
  }

  org() {
    return this.get<{ departments: OrgDepartment[] }>("/api/v1/org");
  }

  createDepartment(payload: Record<string, unknown>) {
    return this.post("/api/v1/org/departments", payload, `create-dept-${Date.now()}`);
  }

  updateDepartment(departmentId: string, payload: Record<string, unknown>) {
    return this.patch(`/api/v1/org/departments/${departmentId}`, payload, `update-dept-${Date.now()}`);
  }

  retireDepartment(departmentId: string) {
    return this.post(
      `/api/v1/org/departments/${departmentId}/retire`,
      {},
      `retire-dept-${Date.now()}`,
    );
  }

  createPosition(departmentId: string, title: string) {
    return this.post(
      "/api/v1/org/positions",
      { department_id: departmentId, title },
      `create-pos-${Date.now()}`,
    );
  }

  reorderDepartments(items: { id: string; display_order: number }[]) {
    return this.post(
      "/api/v1/org/departments/reorder",
      { items },
      `reorder-depts-${Date.now()}`,
    );
  }

  scorecard(periodStart?: string, periodEnd?: string) {
    const params = new URLSearchParams();
    if (periodStart) params.set("period_start", periodStart);
    if (periodEnd) params.set("period_end", periodEnd);
    const q = params.toString();
    return this.get<{ metrics: Record<string, unknown> }>(
      `/api/v1/scorecard${q ? `?${q}` : ""}`,
    );
  }

  objectives(status?: string) {
    const q = status ? `?status=${encodeURIComponent(status)}` : "";
    return this.get<{ items: ObjectiveItem[] }>(`/api/v1/objectives${q}`);
  }

  createObjective(payload: Record<string, unknown>) {
    return this.post("/api/v1/objectives", payload, `objective-${Date.now()}`);
  }

  closeObjective(objectiveId: string) {
    return this.post(
      `/api/v1/objectives/${objectiveId}/close`,
      {},
      `objective-close-${objectiveId}`,
    );
  }

  industryPacks() {
    return this.get<{ industry_packs: IndustryPack[] }>("/api/v1/industry-packs");
  }

  divisions() {
    return this.get<{ divisions: DivisionItem[] }>("/api/v1/divisions");
  }

  proposeDivision(industryPackId: string, name: string, mode: string) {
    return this.post(
      "/api/v1/divisions/proposals",
      { pack_id: industryPackId, name, mode },
      `division-propose-${Date.now()}`,
    );
  }

  activateDivision(divisionId: string) {
    return this.post(
      `/api/v1/divisions/${divisionId}/activate`,
      {},
      `division-activate-${divisionId}`,
    );
  }

  deactivateDivision(divisionId: string) {
    return this.post(
      `/api/v1/divisions/${divisionId}/deactivate`,
      {},
      `division-deactivate-${divisionId}`,
    );
  }

  promotions(status?: string) {
    const q = status ? `?status=${encodeURIComponent(status)}` : "";
    return this.get<{ items: PromotionItem[] }>(`/api/v1/promotions${q}`);
  }

  decidePromotion(promotionId: string, decision: string) {
    return this.post(
      `/api/v1/promotions/${promotionId}/decision`,
      { decision },
      `promo-${promotionId}-${decision}`,
    );
  }

  staffingProposals(status?: string) {
    const q = status ? `?status=${encodeURIComponent(status)}` : "";
    return this.get<{ items: StaffingProposal[] }>(`/api/v1/staffing-proposals${q}`);
  }

  scanStaffingGaps() {
    return this.post("/api/v1/staffing-proposals/scan", {}, `staffing-scan-${Date.now()}`);
  }

  decideStaffingProposal(proposalId: string, decision: string) {
    return this.post(
      `/api/v1/staffing-proposals/${proposalId}/decision`,
      { decision },
      `staffing-${proposalId}-${decision}`,
    );
  }

  crossDepartmentRequests() {
    return this.get<{ items: CrossDeptRequest[] }>("/api/v1/cross-department-requests");
  }

  createCrossDepartmentRequest(payload: Record<string, unknown>) {
    return this.post(
      "/api/v1/cross-department-requests",
      payload,
      `cross-dept-${Date.now()}`,
    );
  }

  acceptCrossDepartmentRequest(requestId: string) {
    return this.post(
      `/api/v1/cross-department-requests/${requestId}/accept`,
      {},
      `cross-dept-accept-${requestId}`,
    );
  }

  activity(status = "open") {
    return this.get<{ items: ActivityItem[] }>(
      `/api/v1/activity?status=${encodeURIComponent(status)}`,
    );
  }

  headquarters() {
    return this.get<HeadquartersResponse>("/api/v1/headquarters");
  }

  createDefaultFloorplan() {
    return this.post("/api/v1/floorplans/default", {}, `floorplan-default-${Date.now()}`);
  }

  appointHead(departmentId: string, principalId: string) {
    return this.post(
      "/api/v1/org/heads",
      { department_id: departmentId, principal_id: principalId },
      `appoint-head-${Date.now()}`,
    );
  }

  vacateHead(departmentId: string) {
    return this.post(
      "/api/v1/org/heads",
      { department_id: departmentId, vacate: true },
      `vacate-head-${Date.now()}`,
    );
  }

  assignPosition(positionId: string, principalId: string, reportsToSeatId?: string) {
    return this.post(
      "/api/v1/org/assignments",
      {
        position_id: positionId,
        principal_id: principalId,
        reports_to_seat_id: reportsToSeatId || undefined,
      },
      `assign-position-${Date.now()}`,
    );
  }

  releaseAssignment(assignmentId: string) {
    return this.post(
      "/api/v1/org/assignments",
      { assignment_id: assignmentId, release: true },
      `release-assignment-${Date.now()}`,
    );
  }

  headInbox() {
    return this.get<{ items: HeadDispatch[] }>("/api/v1/inbox/head");
  }

  assignDispatch(dispatchId: string, assignee: string, action: string, costCents: number) {
    return this.post(
      `/api/v1/dispatches/${dispatchId}/assign`,
      { assignee, action, cost_cents: costCents },
      `assign-${dispatchId}-${assignee}`,
    );
  }

  activateDepartment(projectId: string, departmentId: string) {
    return this.post(
      `/api/v1/projects/${projectId}/departments/${departmentId}/activate`,
      {},
      `activate-${projectId}-${departmentId}`,
    );
  }

  decisions() {
    return this.get<{ items: DecisionItem[] }>("/api/v1/decisions/inbox");
  }

  ownerInbox(status?: string) {
    const q = status ? `?status=${status}` : "";
    return this.get<{ items: OwnerRequest[] }>(`/api/v1/owner-inbox${q}`);
  }

  escalateOwner(
    departmentId: string,
    kind: string,
    subject: string,
    body: string,
    projectId?: string,
  ) {
    return this.post(
      "/api/v1/owner-inbox",
      { department_id: departmentId, kind, subject, body, project_id: projectId },
      `escalate-${Date.now()}`,
    );
  }

  respondOwner(id: string, response: string) {
    return this.post(`/api/v1/owner-inbox/${id}/respond`, { response }, `respond-${id}`);
  }

  policyDecision(id: string, decision: string, reason: string) {
    return this.post(`/api/v1/policy-proposals/${id}/decision`, { decision, reason }, `policy-${id}-${decision}`);
  }

  consultantDecision(id: string, decision: string, reason: string) {
    return this.post(`/api/v1/consultant-proposals/${id}/decision`, { decision, reason }, `consultant-${id}-${decision}`);
  }

  enrollProject(id: string, brief: string) {
    return this.post("/api/v1/projects", { id, brief }, `enroll-${id}`);
  }

  assignGithub(projectId: string, upstream: string) {
    return this.post(`/api/v1/projects/${projectId}/github-assign`, { upstream }, `gh-assign-${projectId}`);
  }

  dispatchBrief(
    projectId: string,
    brief: string,
    departmentBudgets: Record<string, number>,
    acceptance_criteria: string,
  ) {
    return this.post(`/api/v1/projects/${projectId}/dispatch-brief`, {
      brief, department_budgets: departmentBudgets, acceptance_criteria,
    }, `dispatch-${projectId}`);
  }

  dispatchOptions(projectId: string) {
    return this.get<DispatchOptions>(`/api/v1/projects/${projectId}/dispatch-options`);
  }

  dispatchRecommend(projectId: string, useLive = true) {
    return this.post<{
      result?: DispatchRecommendResult;
    } & DispatchRecommendResult>(
      `/api/v1/projects/${projectId}/dispatch-recommend`,
      { use_live: useLive },
      `dispatch-rec-${projectId}-${Date.now()}`,
    );
  }

  approveExpansion(id: string) {
    return this.post(`/api/v1/expansions/${encodeURIComponent(id)}/decision`, {}, `mobile-expansion-${id}`);
  }

  decideMeetingKickoff(id: string, decision: "approved" | "rejected", reason = "", plan?: Record<string, unknown>) {
    return this.post(
      `/api/v1/meetings/decisions/${encodeURIComponent(id)}/decide`,
      { decision, reason, ...(plan ? { plan } : {}) },
      `mobile-kickoff-${id}-${decision}`,
    );
  }

  findCandidates(payload: Record<string, unknown>) {
    return this.post<{ result?: unknown }>("/api/v1/recruiting/generate-candidates", payload, `mobile-find-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`);
  }

  hireCandidate(id: string) {
    return this.post(`/api/v1/recruiting/candidates/${encodeURIComponent(id)}/hire`, {}, `mobile-hire-${id}`);
  }

  passCandidate(id: string) {
    return this.post(`/api/v1/recruiting/candidates/${encodeURIComponent(id)}/dismiss`, {}, `mobile-pass-${id}`);
  }

  fillAllOpenPositions(payload: Record<string, unknown> = {}) {
    return this.post<{ result?: Record<string, unknown> }>(
      "/api/v1/recruiting/fill-all-open-positions",
      { include_heads: true, include_dormant: true, use_ai: true, auto_certify_onboarding: true, ...payload },
      `mobile-fill-open-${Date.now()}`,
    );
  }

  fulfillJobPrompt(projectId: string | null, prompt: string, opts: Record<string, unknown> = {}) {
    const path = projectId
      ? `/api/v1/projects/${encodeURIComponent(projectId)}/fulfill-prompt`
      : "/api/v1/projects/fulfill-prompt";
    return this.post<{ result?: Record<string, unknown> }>(
      path,
      { prompt, use_live_model: true, ...opts },
      `mobile-prompt-${Date.now()}`,
    );
  }

  fixProjectLock(projectId: string, lockId: string, fixAction: string, params: Record<string, unknown> = {}) {
    return this.post<{ result?: Record<string, unknown> }>(
      `/api/v1/projects/${encodeURIComponent(projectId)}/locks/fix`,
      { lock_id: lockId, fix_action: fixAction, params },
      `mobile-fix-lock-${lockId}-${Date.now()}`,
    );
  }

  certifyEmployeeTraining(employeeId: string) {
    return this.post(
      `/api/v1/employees/${encodeURIComponent(employeeId)}/certify-training`,
      {},
      `mobile-cert-emp-${employeeId}-${Date.now()}`,
    );
  }

  activateInvestmentDepartments() {
    return this.post(
      "/api/v1/investments/departments/activate",
      { staff_team: true, place_rooms: true },
      `mobile-inv-activate-${Date.now()}`,
    );
  }

  proposeInvestmentPortfolio(payload: Record<string, unknown>) {
    return this.post(
      "/api/v1/investments/portfolios/propose",
      payload,
      `mobile-inv-propose-${Date.now()}`,
    );
  }

  approvePaperPortfolio(portfolioId: string) {
    return this.post(
      `/api/v1/investments/portfolios/${encodeURIComponent(portfolioId)}/approve-paper`,
      { fetch_live_quotes: true },
      `mobile-inv-approve-${portfolioId}`,
    );
  }

  refreshInvestmentQuotes(portfolioId?: string) {
    return this.post(
      "/api/v1/investments/quotes/refresh",
      portfolioId ? { portfolio_id: portfolioId } : {},
      `mobile-inv-quotes-${Date.now()}`,
    );
  }

  pushSubscriptions() {
    return this.get<{ subscriptions: { id: string; endpoint: string; created_at: string; status: string }[] }>(
      "/api/v1/push/subscriptions",
    );
  }

  pushNotify(subject: string) {
    return this.post<{
      result?: { deliveries?: { id: string; status: string; subject?: string }[] };
      deliveries?: { id: string; status: string; subject?: string }[];
    }>(
      "/api/v1/push/notify",
      { kind: "owner_inbox", subject, test: true },
      `push-test-${Date.now()}`,
    );
  }

  companySettings() {
    return this.get<{ items: CompanySetting[] }>("/api/v1/settings");
  }

  patchCompanySettings(updates: Record<string, SettingValue>) {
    return this.patch<{ result: { items: CompanySetting[] } }>(
      "/api/v1/settings",
      { updates },
      `company-settings-${Date.now()}`,
    );
  }

  resetCompanySettings(keys?: string[], allOverlay = false) {
    return this.post<{ result: { items: CompanySetting[] } }>(
      "/api/v1/settings/reset",
      allOverlay ? { all_overlay: true } : { keys: keys || [] },
      `company-settings-reset-${Date.now()}`,
    );
  }

  secretsStatus() {
    return this.get<{ secrets: SecretStatus[] }>("/api/v1/settings/secrets-status");
  }

  pause() {
    return this.post("/api/v1/company/pause", {}, "pause");
  }

  resume() {
    return this.post("/api/v1/company/resume", {}, "resume");
  }

  listWorkOrderMeasurements() {
    return this.get<{ items: WorkOrderMeasurementItem[] }>("/api/v1/work-orders/measurements");
  }

  getWorkOrderMeasurements(workOrderId: string) {
    return this.get<WorkOrderMeasurementDetail>(
      `/api/v1/work-orders/${encodeURIComponent(workOrderId)}/measurements`,
    );
  }

  completeWorkOrderOutcome(workOrderId: string, outcome: Record<string, unknown>) {
    return this.post(
      `/api/v1/work-orders/${encodeURIComponent(workOrderId)}/complete-outcome`,
      { outcome },
      `measure-complete-${workOrderId}-${Date.now()}`,
    );
  }
}

export type SessionInfo = {
  principal_id: string;
  kind: string;
  access_level: string | null;
  scopes: string[];
};

export type SettingValue = string | number | boolean;

export type CompanySetting = {
  key: string;
  value: SettingValue;
  default: SettingValue;
  source: "overlay" | "env" | "default";
  type: "int" | "float" | "string" | "bool" | "enum";
  editable: boolean;
  restart_required: boolean;
  description: string;
  min?: number;
  max?: number;
  enum_values?: string[];
};

export type SecretStatus = {
  name: string;
  configured: boolean;
};

export type ModelProfileBody = {
  provider: string;
  model: string;
  enabled: boolean;
  thinking_level?: string;
  token_budget?: number;
  capabilities: string[];
  allowed_data: string[];
  credential_ref?: string | null;
  base_url?: string;
  cents_per_1k_tokens?: number | null;
  max_tokens?: number | null;
  headers?: Record<string, string>;
  label?: string;
  notes?: string;
};

export type ModelProfileItem = {
  id: string;
  enabled: boolean;
  body: ModelProfileBody;
  thinking_level?: string;
  token_budget?: number;
  spend_limit_cents?: number;
  spend_limit_usd?: number | null;
  credential_ref?: string | null;
  credential_configured?: boolean;
};

export type ModelUsageSummary = {
  global_token_budget: number;
  total_tokens_used: number;
  total_tokens_remaining: number | null;
  global_utilization_pct: number | null;
  global_budget_exhausted: boolean;
  total_cost_cents: number;
  total_calls: number;
  active_default_profile_id: string | null;
  by_profile: {
    profile_id: string;
    provider: string | null;
    model: string | null;
    thinking_level: string;
    enabled: boolean;
    token_budget: number;
    tokens_used: number;
    tokens_remaining: number | null;
    utilization_pct: number | null;
    budget_exhausted: boolean;
    cost_cents: number;
    cost_usd?: number;
    spend_limit_cents?: number;
    spend_limit_usd?: number | null;
    spend_remaining_cents?: number | null;
    spend_utilization_pct?: number | null;
    spend_limit_exceeded?: boolean;
    call_count: number;
    last_used_at: string | null;
  }[];
  recent_calls: Record<string, unknown>[];
};

export type ProviderPreset = {
  id: string;
  label: string;
  provider: string;
  model: string;
  base_url: string;
  credential_ref: string | null;
  thinking_level?: string;
  capabilities: string[];
  allowed_data: string[];
  cents_per_1k_tokens: number;
};

export type ModelProfilesResponse = {
  profiles: ModelProfileItem[];
  active_keys?: {
    name: string;
    label: string;
    provider: string;
    configured: boolean;
    source: string;
    masked: string;
  }[];
  presets?: ProviderPreset[];
  providers?: string[];
  capabilities_catalog?: string[];
  data_classifications?: string[];
};

export type ModelRoleAssignmentRow = {
  scope_kind: "company" | "department" | "position" | "employee" | "task";
  scope_id: string;
  label: string;
  department_id?: string | null;
  department_name?: string;
  direct_profile_id?: string | null;
  effective_profile_id?: string | null;
  inherited_from: string;
  effective_profile?: {
    id: string;
    provider?: string;
    model?: string;
    enabled?: boolean;
    base_url?: string;
    credential_ref?: string | null;
    credential_configured?: boolean;
  } | null;
};

export type ModelAssignmentsResponse = {
  current: Record<string, unknown>[];
  roles: ModelRoleAssignmentRow[];
  history: Record<string, unknown>[];
};

export type ModelProbeResult = {
  profile_id: string;
  provider: string;
  model: string;
  base_url?: string;
  enabled: boolean;
  credential_ref?: string | null;
  credential_configured: boolean;
  ready: boolean;
  live_checked: boolean;
  detail?: string;
};

export type ModelResolveResult = {
  profile_id: string;
  provider: string;
  model: string;
  benchmark_source?: string;
  credential_ref?: string | null;
  credential_configured?: boolean;
};

export type DispatchTemplate = { id: string; label: string; body: string };

export type DispatchOptions = {
  project_id: string;
  brief_default: string;
  fields: {
    brief: { templates: DispatchTemplate[] };
    acceptance_criteria: { templates: DispatchTemplate[] };
    department_budgets: {
      min_cents: number;
      max_cents: number;
      presets_cents: number[];
    };
  };
  departments: {
    id: string;
    name: string;
    status: string;
    dispatchable: boolean;
    seat_status: string;
    principal_id?: string | null;
  }[];
};

export type DispatchRecommendResult = {
  source: string;
  live_attempted: boolean;
  brief: string;
  acceptance_criteria: string;
  departments: { id: string; budget_cents: number; recommended: boolean }[];
  notes: string[];
};

export type PairingRedeem = {
  token: string;
  principal_id: string;
  base_url: string;
  access_level: string;
  label: string;
  scopes: string[];
  tailscale_auth_key?: string;
  vpn: { provider: string; status: string };
};

export async function redeemPairing(baseUrl: string, ticket: string): Promise<PairingRedeem> {
  const root = baseUrl.replace(/\/$/, "");
  const r = await fetch(`${root}/api/v1/remote-access/redeem`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ payload: { ticket } }),
  });
  if (!r.ok) throw new Error(`${r.status}: ${await r.text()}`);
  return r.json();
}

export type DecisionItem = {
  id: string;
  kind: string;
  title: string;
  summary: string;
  project_id: string | null;
};

export type OwnerRequest = {
  id: string;
  subject: string;
  body: string;
  kind: string;
  department_id: string;
  status: string;
};

export type OrgAssignment = {
  id: string;
  position_id: string;
  department_id: string;
  principal_id: string;
  status: string;
};

export type OrgDepartment = {
  id: string;
  name: string;
  initially_active: number | boolean;
  origin?: string;
  status?: string;
  display_order?: number;
  parent_department_id?: string | null;
  seat: {
    id?: string;
    status: string;
    principal_id: string | null;
    title: string;
  };
  assignments: OrgAssignment[];
  positions?: { id: string; title: string; status: string }[];
};

export type HeadDispatch = {
  id: string;
  project_id: string;
  department_id: string;
  head_principal_id: string | null;
  brief: string;
  acceptance_criteria: string;
  budget_cents: number;
  status: string;
};

export type ObjectiveItem = {
  id: string;
  title: string;
  due_at: string;
  status: string;
  division_id?: string | null;
};

export type IndustryPack = {
  id: string;
  industry: string;
  minimal_departments: unknown[];
  full_departments: unknown[];
};

export type DivisionItem = {
  id: string;
  name: string;
  industry_pack_id: string;
  mode: string;
  status: string;
};

export type PromotionItem = {
  id: string;
  employee_id: string;
  from_level: string;
  to_level: string;
  status: string;
};

export type StaffingProposal = {
  id: string;
  kind: string;
  position_id: string;
  cost_estimate_cents: number;
  rationale: string;
  status: string;
};

export type CrossDeptRequest = {
  id: string;
  project_id: string;
  requesting_department_id: string;
  delivering_department_id: string;
  subject: string;
  status: string;
};

export type ActivityItem = {
  id: string;
  kind: string;
  status: string;
  department_id?: string | null;
  room_id?: string | null;
  participants?: string[];
};

export type CustomSpriteImageMeta = {
  url: string;
  filename: string;
  mime_type: string;
  width: number;
  height: number;
  size_bytes: number;
  sha256: string;
  updated_at?: string;
};

export type WorkerSpriteData = {
  sprite_set: string;
  body: string | null;
  palette: string | null;
  accessories: Record<string, unknown> | unknown[];
  custom_image?: CustomSpriteImageMeta | null;
};

export type SpriteSetSpec = {
  id: string;
  layers: Record<string, string[]>;
  allowed_palettes: string[];
  body: string[];
};

export type HqRoomWorker = {
  employee_id: string;
  display_name: string;
  position_id: string;
  headline?: string | null;
  sprite: WorkerSpriteData | null;
};

export type HqRoom = {
  id: string;
  floorplan_id?: string | null;
  department_id?: string | null;
  department_name?: string | null;
  room_type?: string | null;
  label?: string | null;
  source_project?: string | null;
  grid_x?: number;
  grid_y?: number;
  width?: number;
  height?: number;
  capacity?: number;
  status: string;
  workers?: HqRoomWorker[];
  open_activity_count?: number;
};

export type HqFloorplan = {
  id: string;
  division_id?: string | null;
  name: string;
  grid_cols: number;
  grid_rows: number;
  rooms: HqRoom[];
};

export type HeadquartersResponse = {
  floorplans: HqFloorplan[];
  active_floorplan_id?: string | null;
  rooms: HqRoom[];
  expansions: Record<string, unknown>[];
  room_count: number;
  open_activity_count?: number;
  unmet_requirements: {
    department_id: string;
    required_room_type: string;
    min_capacity: number;
    actual_capacity: number;
  }[];
  occupancy_note: string;
  source: string;
};

export type RoomDetailResponse = {
  room: HqRoom;
  purpose: string;
  tasks: Record<string, unknown>[];
  deliverables: Record<string, unknown>[];
  queue: Record<string, unknown>[];
  staff: {
    id: string;
    display_name: string;
    position_id: string;
    status: string;
    sprite?: WorkerSpriteData | null;
  }[];
  costs: {
    simulated_spend_cents: number;
    reserved_cents: number;
  };
  occupancy_note: string;
};

export type WorkOrderMeasurementPhase = {
  metrics: Record<string, number>;
  created_at: string;
  created_by?: string;
};

export type WorkOrderMeasurementItem = {
  work_order_id: string;
  proposal_id?: string;
  status: string;
  baseline: WorkOrderMeasurementPhase | null;
  after: WorkOrderMeasurementPhase | null;
  deltas: Record<string, number> | null;
};

export type WorkOrderMeasurementDetail = {
  work_order_id: string;
  baseline: (WorkOrderMeasurementPhase & { id?: string }) | null;
  after: (WorkOrderMeasurementPhase & { id?: string }) | null;
  deltas: Record<string, number> | null;
};

export type WorkerCard = {
  identity: {
    id: string;
    display_name: string;
    position_id: string;
    headline: string | null;
    background: string;
    employee_type?: "ai" | "human";
    is_human?: boolean;
    attributes: Record<string, unknown>;
  };
  employee_type?: "ai" | "human";
  is_human?: boolean;
  viewpoint: string | null;
  strengths: string[];
  skills: { id: string; name: string; platform: string }[];
  position_assignments: {
    id: string;
    position_id: string;
    department_id: string;
    title: string;
  }[];
  responsibilities?: string[];
  operating_guidelines?: string[];
  decision_principles?: string[];
  tools?: string[];
  tags?: string[];
  seniority?: string;
  voice?: Record<string, unknown>;
  custom_attributes?: Record<string, unknown>;
  sprite: WorkerSpriteData | null;
  sprite_placeholder: { kind: "neutral"; label: string };
};
