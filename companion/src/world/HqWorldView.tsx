import { useMemo, useState } from "react";
import type {
  ActivityItem,
  ApiClient,
  HeadquartersResponse,
  HqRoom,
  RoomDetailResponse,
  SpriteSetSpec,
  WorkerCard,
} from "../api/client";
import { ACTIVITY_COLORS, SpriteAvatar, SpriteCustomizer, SpriteFigureGroup } from "./SpriteAvatar";
import { furnitureKind, themeForRoom } from "./roomArt";

type ViewMode = "iso" | "plan" | "list";

const TILE_W = 46;
const TILE_H = 23;
const WALL_ACTIVE = 24;
const WALL_PLANNED = 10;

function isoPt(gx: number, gy: number, ox: number, oy: number) {
  return {
    x: ox + (gx - gy) * TILE_W,
    y: oy + (gx + gy) * TILE_H,
  };
}

function IsoRoomFurniture({ kind, cx, cy }: { kind: string; cx: number; cy: number }) {
  return (
    <g transform={`translate(${cx}, ${cy}) scale(0.85)`} className="iso-furniture" data-furniture={kind}>
      {kind === "conference" ? (
        <>
          <ellipse cx={0} cy={4} rx={15} ry={7} fill="rgba(59,130,246,0.3)" stroke="#93c5fd" strokeWidth={0.9} />
          <circle cx={0} cy={-4} r={4.2} fill="rgba(56,189,248,0.28)" stroke="#7dd3fc" strokeWidth={0.8} />
        </>
      ) : kind === "workstation" ? (
        <>
          <polygon points="-13,2 0,-4 13,2 0,8" fill="#334155" stroke="#94a3b8" strokeWidth={0.7} />
          <polygon points="-8,-1 -1,-5 -1,-10 -8,-6" fill="#0c4a6e" stroke="#38bdf8" strokeWidth={0.8} />
          <polygon points="1,-5 8,-1 8,-6 1,-10" fill="#0c4a6e" stroke="#38bdf8" strokeWidth={0.8} />
        </>
      ) : kind === "inspection" ? (
        <>
          <polygon points="-13,3 0,-3 13,3 0,9" fill="#1e293b" stroke="#34d399" strokeWidth={0.8} />
          <path d="M -7 2 L -7 -7 Q 0 -12 7 -7 L 7 2" fill="none" stroke="#6ee7b7" strokeWidth={1.4} />
        </>
      ) : kind === "campaign" ? (
        <>
          <path className="campaign-podium" d="M -10 4 L 0 -1 L 10 4 L 0 9 Z" fill="#475569" stroke="#bae6fd" strokeWidth={0.8} />
          <rect x={4} y={-13} width={1.3} height={18} fill="#cbd5e1" />
          <path className="campaign-banner" d="M 5.3 -13 L 15 -9.5 L 12 -6 L 15 -2.5 L 5.3 -4.5 Z" fill="#38bdf8" stroke="#bae6fd" strokeWidth={0.6} />
        </>
      ) : kind === "rack" ? (
        <>
          <rect x={-8} y={-12} width={7} height={18} rx={1.2} fill="#0f172a" stroke="#67e8f9" strokeWidth={0.8} />
          <rect x={2} y={-12} width={7} height={18} rx={1.2} fill="#0f172a" stroke="#67e8f9" strokeWidth={0.8} />
          <circle cx={-5} cy={-8} r={0.9} fill="#34d399" />
          <circle cx={5} cy={-8} r={0.9} fill="#38bdf8" />
        </>
      ) : kind === "atelier" || kind === "studio" ? (
        <>
          <polygon points="-11,4 0,-1 11,4 0,9" fill="#2e1065" stroke="#d8b4fe" strokeWidth={0.8} />
          <circle cx={-4} cy={-6} r={2.3} fill="#f472b6" />
          <circle cx={2} cy={-8} r={2.1} fill="#38bdf8" />
          <circle cx={6} cy={-4} r={1.8} fill="#34d399" />
        </>
      ) : (
        <>
          <polygon points="-11,3 0,-2 11,3 0,8" fill="#334155" stroke="#93c5fd" strokeWidth={0.7} />
          <rect x={-4} y={-5} width={8} height={4.5} rx={0.8} fill="#0f172a" stroke="#60a5fa" strokeWidth={0.7} />
        </>
      )}
    </g>
  );
}

export function HqWorldView({
  api,
  headquarters,
  activity,
  spriteSets,
  canManage,
  onMutated,
}: {
  api: ApiClient;
  headquarters: HeadquartersResponse | null;
  activity: ActivityItem[];
  spriteSets: SpriteSetSpec[];
  canManage: boolean;
  onMutated: () => Promise<void>;
}) {
  const [viewMode, setViewMode] = useState<ViewMode>("iso");
  const [selectedFloorId, setSelectedFloorId] = useState<string>("");
  const [zoom, setZoom] = useState(1);
  const [selectedRoomId, setSelectedRoomId] = useState<string | null>(null);
  const [roomDetail, setRoomDetail] = useState<RoomDetailResponse | null>(null);
  const [roomLoading, setRoomLoading] = useState(false);
  const [selectedWorker, setSelectedWorker] = useState<WorkerCard | null>(null);
  const [inspectorErr, setInspectorErr] = useState<string | null>(null);

  const floorplans = headquarters?.floorplans || [];
  const activePlan = useMemo(() => {
    if (!floorplans.length) return null;
    return (
      floorplans.find((p) => p.id === selectedFloorId)
      || floorplans.find((p) => p.id === headquarters?.active_floorplan_id)
      || floorplans[floorplans.length - 1]
    );
  }, [floorplans, selectedFloorId, headquarters?.active_floorplan_id]);

  const rooms: HqRoom[] = useMemo(() => {
    if (!headquarters) return [];
    if (activePlan) {
      return (headquarters.rooms || []).filter((r) => r.floorplan_id === activePlan.id);
    }
    return headquarters.rooms || [];
  }, [headquarters, activePlan]);

  const activityByRoom = useMemo(() => {
    const map = new Map<string, ActivityItem[]>();
    for (const item of activity) {
      const rid =
        item.room_id
        || rooms.find((r) => r.department_id && r.department_id === item.department_id)?.id;
      if (!rid) continue;
      const arr = map.get(rid) || [];
      arr.push(item);
      map.set(rid, arr);
    }
    return map;
  }, [activity, rooms]);

  async function inspectRoom(roomId: string) {
    setSelectedRoomId(roomId);
    setSelectedWorker(null);
    setInspectorErr(null);
    setRoomLoading(true);
    try {
      setRoomDetail(await api.roomDetail(roomId));
    } catch (e) {
      setRoomDetail(null);
      setInspectorErr(e instanceof Error ? e.message : String(e));
    } finally {
      setRoomLoading(false);
    }
  }

  async function inspectWorker(employeeId: string) {
    setInspectorErr(null);
    try {
      setSelectedWorker(await api.workerCard(employeeId));
    } catch (e) {
      setInspectorErr(e instanceof Error ? e.message : String(e));
    }
  }

  const cols = activePlan?.grid_cols || 4;
  const rows = activePlan?.grid_rows || 4;
  const isoW = (cols + rows) * TILE_W + 130;
  const isoH = (cols + rows) * TILE_H + 140;
  const isoOx = rows * TILE_W + 65;
  const isoOy = 62;

  const sortedRooms = useMemo(() => {
    return [...rooms].sort((a, b) => {
      const da = ((a.grid_x || 0) + (a.width || 1)) + ((a.grid_y || 0) + (a.height || 1));
      const db = ((b.grid_x || 0) + (b.width || 1)) + ((b.grid_y || 0) + (b.height || 1));
      return da - db;
    });
  }, [rooms]);

  return (
    <div className="card hq-companion-world">
      <div className="section-head">
        <h2>Interactive HQ world</h2>
        <div className="chip-row">
          {(["iso", "plan", "list"] as ViewMode[]).map((m) => (
            <button
              key={m}
              type="button"
              className={`chip ${viewMode === m ? "primary" : ""}`}
              onClick={() => setViewMode(m)}
            >
              {m === "iso" ? "Isometric" : m === "plan" ? "2D Plan" : "List"}
            </button>
          ))}
        </div>
      </div>
      <p className="muted" style={{ marginTop: 0 }}>
        Persisted floorplans, architectural interiors, and character sprites. Occupancy is not running-model count.
      </p>

      {floorplans.length > 1 && (
        <div style={{ marginBottom: "0.5rem" }}>
          <label htmlFor="companion-floor-select">Floorplan</label>
          <select
            id="companion-floor-select"
            value={activePlan?.id || ""}
            onChange={(e) => setSelectedFloorId(e.target.value)}
          >
            {floorplans.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.rooms.length} rooms)
              </option>
            ))}
          </select>
        </div>
      )}

      {(headquarters?.unmet_requirements || []).length > 0 && (
        <div className="chip-row" style={{ marginBottom: "0.5rem" }}>
          {headquarters!.unmet_requirements.map((gap) => (
            <span key={`${gap.department_id}-${gap.required_room_type}`} className="tag tag-warning">
              {gap.department_id}: needs {gap.required_room_type} ({gap.actual_capacity}/{gap.min_capacity})
            </span>
          ))}
        </div>
      )}

      {viewMode !== "list" && (
        <div className="hq-companion-stage">
          <div className="hq-companion-cam">
            <button type="button" onClick={() => setZoom((z) => Math.min(2.2, +(z * 1.18).toFixed(2)))}>+</button>
            <button type="button" onClick={() => setZoom((z) => Math.max(0.65, +(z * 0.84).toFixed(2)))}>−</button>
            <button type="button" onClick={() => setZoom(1)}>Fit</button>
          </div>

          {!rooms.length ? (
            <p className="panel-empty" style={{ padding: "2rem 1rem", textAlign: "center" }}>
              No persisted rooms yet. Create a default floorplan under Manage → Ops.
            </p>
          ) : viewMode === "iso" ? (
            <div style={{ overflow: "auto", width: "100%" }}>
              <svg
                viewBox={`0 0 ${isoW} ${isoH}`}
                style={{ width: `${Math.round(zoom * 100)}%`, minWidth: "100%", height: "auto", display: "block" }}
                role="img"
                aria-label="Interactive isometric corporate headquarters"
              >
                {activePlan && (
                  <polygon
                    points={[
                      isoPt(0, 0, isoOx, isoOy),
                      isoPt(cols, 0, isoOx, isoOy),
                      isoPt(cols, rows, isoOx, isoOy),
                      isoPt(0, rows, isoOx, isoOy),
                    ].map((p) => `${p.x},${p.y}`).join(" ")}
                    fill="#0c1528"
                    stroke="rgba(120,170,255,0.28)"
                    strokeWidth={1.1}
                  />
                )}
                {sortedRooms.map((room, index) => {
                  const gx = room.grid_x ?? (index % 4);
                  const gy = room.grid_y ?? Math.floor(index / 4);
                  const rw = room.width ?? 1;
                  const rh = room.height ?? 1;
                  const pTop = isoPt(gx, gy, isoOx, isoOy);
                  const pRight = isoPt(gx + rw, gy, isoOx, isoOy);
                  const pBottom = isoPt(gx + rw, gy + rh, isoOx, isoOy);
                  const pLeft = isoPt(gx, gy + rh, isoOx, isoOy);
                  const cx = (pTop.x + pBottom.x) / 2;
                  const cy = (pTop.y + pBottom.y) / 2;
                  const planned = room.status === "planned" || room.status === "proposed";
                  const wallH = planned ? WALL_PLANNED : WALL_ACTIVE;
                  const theme = themeForRoom(room.room_type || room.source_project);
                  const kind = furnitureKind(room.room_type || room.source_project);
                  const sessions = activityByRoom.get(room.id) || [];
                  const selected = selectedRoomId === room.id;
                  const label = (room.label || room.room_type || room.id).slice(0, 14);

                  return (
                    <g
                      key={room.id}
                      data-room-id={room.id}
                      tabIndex={0}
                      role="button"
                      aria-label={`${room.label || room.room_type || room.id} room`}
                      style={{ cursor: "pointer" }}
                      onClick={() => void inspectRoom(room.id)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          void inspectRoom(room.id);
                        }
                      }}
                    >
                      <polygon
                        points={`${pTop.x},${pTop.y} ${pRight.x},${pRight.y} ${pBottom.x},${pBottom.y} ${pLeft.x},${pLeft.y}`}
                        fill={planned ? "#2a2040" : theme.floorA}
                        stroke={selected ? "#ffffff" : theme.trim}
                        strokeWidth={selected ? 2 : 1}
                      />
                      <polygon
                        points={`${pLeft.x},${pLeft.y} ${pTop.x},${pTop.y} ${pTop.x},${pTop.y - wallH} ${pLeft.x},${pLeft.y - wallH}`}
                        fill={planned ? "#3b1d75" : theme.wallLeft}
                        stroke={theme.trim}
                        strokeWidth={0.7}
                      />
                      <polygon
                        points={`${pTop.x},${pTop.y} ${pRight.x},${pRight.y} ${pRight.x},${pRight.y - wallH} ${pTop.x},${pTop.y - wallH}`}
                        fill={planned ? "#2e155c" : theme.wallRight}
                        stroke={theme.trim}
                        strokeWidth={0.7}
                      />
                      {!planned && <IsoRoomFurniture kind={kind} cx={cx} cy={cy - 2} />}
                      {(room.workers || []).slice(0, 4).map((w, wi) => (
                        <g
                          key={w.employee_id}
                          transform={`translate(${cx - 10 + wi * 11}, ${cy + 2}) scale(0.55)`}
                          data-worker-id={w.employee_id}
                          onClick={(e) => {
                            e.stopPropagation();
                            void inspectWorker(w.employee_id);
                          }}
                        >
                          <SpriteFigureGroup
                            employeeId={w.employee_id}
                            displayName={w.display_name}
                            sprite={w.sprite}
                            activityKind={sessions[0]?.kind || null}
                          />
                        </g>
                      ))}
                      <rect
                        x={cx - 28}
                        y={pBottom.y - 10}
                        width={56}
                        height={12}
                        rx={6}
                        fill="rgba(7,11,20,0.88)"
                        stroke={sessions.length ? "#f5b942" : theme.trim}
                        strokeWidth={0.8}
                      />
                      <text x={cx} y={pBottom.y - 2} textAnchor="middle" fill="#f1f5f9" fontSize={6.8} fontWeight={600}>
                        {label}
                      </text>
                      {sessions.length > 0 && (
                        <circle
                          cx={pRight.x - 6}
                          cy={pRight.y - wallH + 2}
                          r={5}
                          fill={ACTIVITY_COLORS[sessions[0].kind] || "#f5b942"}
                          stroke="#070b14"
                          strokeWidth={1}
                        />
                      )}
                    </g>
                  );
                })}
              </svg>
            </div>
          ) : (
            <div style={{ overflow: "auto", width: "100%" }}>
              <svg
                viewBox="0 0 640 380"
                style={{ width: `${Math.round(zoom * 100)}%`, minWidth: "100%", height: "auto", display: "block" }}
                role="img"
                aria-label="2D tactical floorplan"
              >
                <rect x={16} y={16} width={608} height={348} rx={8} fill="#0b1324" stroke="rgba(120,170,255,0.28)" />
                {rooms.map((room, index) => {
                  const cw = 608 / cols;
                  const ch = 348 / rows;
                  const gx = room.grid_x ?? (index % cols);
                  const gy = room.grid_y ?? Math.floor(index / cols);
                  const x = 16 + gx * cw + 3;
                  const y = 16 + gy * ch + 3;
                  const w = (room.width ?? 1) * cw - 6;
                  const h = (room.height ?? 1) * ch - 6;
                  const theme = themeForRoom(room.room_type || room.source_project);
                  const sessions = activityByRoom.get(room.id) || [];
                  return (
                    <g
                      key={room.id}
                      style={{ cursor: "pointer" }}
                      onClick={() => void inspectRoom(room.id)}
                    >
                      <rect
                        x={x}
                        y={y}
                        width={w}
                        height={h}
                        rx={6}
                        fill={theme.floorA}
                        stroke={selectedRoomId === room.id ? "#ffffff" : theme.trim}
                        strokeWidth={selectedRoomId === room.id ? 2 : 1.1}
                      />
                      <text x={x + 6} y={y + 14} fill="#f8fafc" fontSize={9.5} fontWeight={700}>
                        {(room.label || room.room_type || room.id).slice(0, 14)}
                      </text>
                      {(room.workers || []).slice(0, 4).map((worker, wi) => (
                        <g
                          key={worker.employee_id}
                          transform={`translate(${x + 15 + wi * 18}, ${y + h - 13}) scale(0.45)`}
                          onClick={(e) => {
                            e.stopPropagation();
                            void inspectWorker(worker.employee_id);
                          }}
                        >
                          <SpriteFigureGroup
                            employeeId={worker.employee_id}
                            displayName={worker.display_name}
                            sprite={worker.sprite}
                            activityKind={sessions[0]?.kind || null}
                          />
                        </g>
                      ))}
                      {sessions.length > 0 && (
                        <circle cx={x + w - 9} cy={y + 10} r={4.5} fill="#f5b942" />
                      )}
                    </g>
                  );
                })}
              </svg>
            </div>
          )}
        </div>
      )}

      {viewMode === "list" && (
        <div>
          {rooms.map((room) => (
            <button
              key={room.id}
              type="button"
              className={`list-row ${selectedRoomId === room.id ? "active" : ""}`}
              onClick={() => void inspectRoom(room.id)}
            >
              <strong>{room.label || room.room_type || room.id}</strong>
              <span className="muted">
                {room.room_type || room.source_project} · {room.status} · staff {(room.workers || []).length} · open sessions{" "}
                {(activityByRoom.get(room.id) || []).length}
              </span>
            </button>
          ))}
          {!rooms.length && <p className="panel-empty">No persisted rooms.</p>}
        </div>
      )}

      {inspectorErr && <p className="error">{inspectorErr}</p>}
      {roomLoading && <p className="muted">Loading room detail…</p>}

      {roomDetail && !roomLoading && (
        <div className="card nested-card">
          <div className="detail-toolbar">
            <strong>{roomDetail.room.label || roomDetail.room.room_type || roomDetail.room.id}</strong>
            <button type="button" onClick={() => { setRoomDetail(null); setSelectedRoomId(null); }}>Close</button>
          </div>
          <p className="muted" style={{ marginTop: 0 }}>{roomDetail.purpose}</p>
          <div className="muted">
            Status: {roomDetail.room.status} · Tasks: {roomDetail.tasks.length} · Deliverables: {roomDetail.deliverables.length} ·
            Simulated: {roomDetail.costs.simulated_spend_cents}¢ · Reserved: {roomDetail.costs.reserved_cents}¢
          </div>
          {roomDetail.staff.length > 0 && (
            <div className="chip-row" style={{ marginTop: "0.5rem" }}>
              {roomDetail.staff.map((member) => (
                <button
                  key={member.id}
                  type="button"
                  className="chip"
                  style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}
                  onClick={() => void inspectWorker(member.id)}
                >
                  <SpriteAvatar employeeId={member.id} displayName={member.display_name} sprite={member.sprite} size={24} />
                  <span>{member.display_name}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {selectedWorker && (
        <div className="card nested-card">
          <div className="detail-toolbar">
            <div style={{ display: "flex", gap: "0.65rem", alignItems: "center" }}>
              <SpriteAvatar
                employeeId={selectedWorker.identity.id}
                displayName={selectedWorker.identity.display_name}
                sprite={selectedWorker.sprite}
                size={68}
              />
              <div>
                <strong>{selectedWorker.identity.display_name}</strong>
                <div className="muted">{selectedWorker.identity.headline || selectedWorker.identity.position_id}</div>
              </div>
            </div>
            <button type="button" onClick={() => setSelectedWorker(null)}>Close</button>
          </div>
          <div className="muted">Viewpoint: {selectedWorker.viewpoint || "not set"}</div>
          <div className="muted">
            Sprite: {selectedWorker.sprite
              ? `${selectedWorker.sprite.sprite_set} · ${selectedWorker.sprite.body || "round"} · ${selectedWorker.sprite.palette || "cosmic"}`
              : "neutral placeholder"}
          </div>
          <SpriteCustomizer
            employeeId={selectedWorker.identity.id}
            displayName={selectedWorker.identity.display_name}
            initialSprite={selectedWorker.sprite}
            spriteSets={spriteSets}
            canManage={canManage}
            onSave={async (payload) => {
              await api.setWorkerSprite(selectedWorker.identity.id, payload);
              await onMutated();
              setSelectedWorker(await api.workerCard(selectedWorker.identity.id));
            }}
          />
        </div>
      )}
    </div>
  );
}
