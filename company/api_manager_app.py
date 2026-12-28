"""Small native desktop API Manager app for FS-Corporation.

Provides:
- First-class local API key vault management (<data_dir>/secrets.env, 0600,
  never stored in SQLite, browser state, URLs, or logs; hot-reloaded live)
- Quick switching between configured LLM / Agent API models and thinking levels
  (off / low / medium / high / max)
- Live model discovery & key testing (current Gemini v1beta, OpenAI-compatible,
  Anthropic, and local keyless Ollama/LM Studio/vLLM)
- Role assignment and live persisted token budget & usage tracking

Works seamlessly against either a running loopback FS-Corporation HTTP service
(using owner.token) or directly against the persisted SQLite database when the
control service is stopped.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from company import __version__
from company.desktop_launcher import default_data_dir, probe_health
from company.local_secrets import (
    KNOWN_PROVIDER_KEYS,
    delete_local_secret,
    list_api_key_inventory,
    load_local_secrets_into_env,
    secrets_file_path,
    set_local_secret,
)
from company.model_provider import (
    ALL_PROVIDERS,
    DEFAULT_BASE_URLS,
    DEFAULT_CREDENTIAL_ENVS,
    LOCAL_KEYLESS_PROVIDERS,
    PROVIDER_PRESETS,
    THINKING_LEVELS,
    list_provider_models,
    test_api_key as provider_test_api_key,
)

CAPABILITIES_DEFAULT = [
    "text",
    "code_review",
    "code_generation",
    "reasoning",
    "tool_use",
    "vision",
    "planning",
    "image_generation",
]


def format_tokens(count: int | None) -> str:
    if count is None:
        return "∞"
    n = int(count)
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k"
    return str(n)


def format_usd_cents(cents: int | None) -> str:
    return f"${(int(cents or 0)) / 100:.2f}"


class ApiManagerBackend:
    """Unified adapter targeting either live loopback HTTP API or direct SQLite DB."""

    def __init__(
        self,
        *,
        data_dir: Path | None = None,
        base_url: str | None = None,
        token: str | None = None,
        actor: str = "human-ceo",
    ):
        self.data_dir = (data_dir or default_data_dir()).expanduser()
        self.db_path = self.data_dir / "company.db"
        self.token_path = self.data_dir / "owner.token"
        self.actor = actor
        self.base_url = (base_url or "").strip().rstrip("/")
        self.token = (token or "").strip()
        self._company = None
        self.mode = "direct"
        self._is_remote_http = False

        # Load owner-local 0600 secrets.env into process env and expose data_dir for hot-sync
        os.environ["FS_CORP_DATA_DIR"] = str(self.data_dir)
        load_local_secrets_into_env(self.data_dir)

        if not self.token and self.token_path.is_file():
            try:
                self.token = self.token_path.read_text(encoding="utf-8").strip()
            except OSError:
                self.token = ""

        # Auto-discover running local loopback server when base_url not explicitly provided
        if self.base_url:
            self.mode = "http"
            from urllib.parse import urlsplit
            host = (urlsplit(self.base_url).hostname or "").lower()
            self._is_remote_http = host not in ("127.0.0.1", "localhost", "::1")
        elif self.token:
            for candidate_port in range(8000, 8006):
                if probe_health("127.0.0.1", candidate_port, timeout=0.35) is not None:
                    self.base_url = f"http://127.0.0.1:{candidate_port}"
                    self.mode = "http"
                    self._is_remote_http = False
                    break

    def close(self) -> None:
        if self._company is not None:
            self._company.close()
            self._company = None

    def _get_company(self):
        if self._company is None:
            from company.core import Company

            self.data_dir.mkdir(parents=True, exist_ok=True)
            c = Company(str(self.db_path))
            c.bootstrap_starter_workspace(self.actor)
            self._company = c
        return self._company

    def _http(self, method: str, path: str, payload: dict | None = None, *, idem: str | None = None) -> dict:
        url = f"{self.base_url}{path}"
        headers = {"Authorization": f"Bearer {self.token}"}
        data = None
        if idem:
            headers["Idempotency-Key"] = idem
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps({"payload": payload}).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=15.0) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(detail)
                if isinstance(parsed, dict) and parsed.get("detail"):
                    detail = str(parsed["detail"])
            except Exception:
                pass
            raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc

    def _idem(self, prefix: str) -> str:
        return f"apiman-{prefix}-{int(time.time() * 1000)}"

    # ---- Local 0600 API Key Vault operations (never sent over HTTP / never stored in SQLite) ----

    def list_api_keys(self, extra_names: list[str] | tuple[str, ...] = ()) -> list[dict]:
        load_local_secrets_into_env(self.data_dir)
        return list_api_key_inventory(self.data_dir, extra_names=extra_names)

    def save_api_key(self, env_name: str, value: str) -> dict:
        rec = set_local_secret(self.data_dir, env_name, value)
        # Immediately notify a running local loopback control plane to hot-reload secrets.env
        if self.mode == "http" and not self._is_remote_http and self.token:
            try:
                self._http("GET", "/api/v1/company/api-connection")
            except Exception:
                pass
        return rec

    def delete_api_key(self, env_name: str) -> bool:
        deleted = delete_local_secret(self.data_dir, env_name)
        if deleted and self.mode == "http" and not self._is_remote_http and self.token:
            try:
                self._http("GET", "/api/v1/company/api-connection")
            except Exception:
                pass
        return deleted

    def test_api_key(self, env_name: str, *, provider: str | None = None, base_url: str | None = None) -> dict:
        load_local_secrets_into_env(self.data_dir)
        upper = (env_name or "").strip().upper()
        if upper in ("GITHUB_TOKEN", "GH_TOKEN") or (provider or "").strip().lower() == "github":
            from company.github_pat import github_pat_status

            st = github_pat_status(self.data_dir, probe_live=True)
            return {
                "ok": bool(st.get("connected")),
                "provider": "github",
                "detail": st.get("detail") or "GitHub token check complete",
                "models_count": int(st.get("private_repo_count") or 0) + int(st.get("public_repo_count") or 0),
                "login": st.get("login"),
                "private_repo_count": st.get("private_repo_count", 0),
                "public_repo_count": st.get("public_repo_count", 0),
            }
        return provider_test_api_key(env_name, provider=provider, base_url=base_url)

    def discover_models(
        self,
        provider: str,
        *,
        base_url: str | None = None,
        credential_ref: str | None = None,
    ) -> dict:
        load_local_secrets_into_env(self.data_dir)
        return list_provider_models(provider, base_url=base_url, credential_ref=credential_ref)

    # ---- Profile, Thinking, Role & Budget operations ----

    def snapshot(self) -> dict:
        load_local_secrets_into_env(self.data_dir)
        if self.mode == "http":
            mp = self._http("GET", "/api/v1/model-profiles")
            ma = self._http("GET", "/api/v1/model-assignments")
            mu = self._http("GET", "/api/v1/model-usage?limit=25")
            profiles = mp.get("profiles", [])
            extra_refs = [p.get("credential_ref") for p in profiles if p.get("credential_ref")]
            if self._is_remote_http:
                # Query remote server's configured keys honestly (never shows Mac-local keys as server state)
                remote_active = {k["name"]: k for k in (mp.get("active_keys") or [])}
                try:
                    sec = self._http("GET", "/api/v1/settings/secrets-status").get("secrets", [])
                except Exception:
                    sec = []
                sec_map = {s["name"]: bool(s.get("configured")) for s in sec if isinstance(s, dict) and s.get("name")}
                label_by_name = {k: (lbl, prov) for k, lbl, prov in KNOWN_PROVIDER_KEYS}
                ordered = [k for k, _, _ in KNOWN_PROVIDER_KEYS]
                for ref in list(remote_active.keys()) + extra_refs:
                    if ref and ref not in ordered:
                        ordered.append(ref)
                api_keys = []
                for name in ordered:
                    act = remote_active.get(name)
                    cfg = bool(act) or bool(sec_map.get(name))
                    lbl, prov = label_by_name.get(name, ("Custom Credential", "openai-compatible"))
                    api_keys.append({
                        "name": name,
                        "label": lbl,
                        "provider": prov,
                        "configured": cfg,
                        "source": (act.get("source") if act else "remote_server") if cfg else "missing",
                        "masked": (act.get("masked") if act else "configured on server") if cfg else "",
                    })
                secrets_loc = f"Remote server ({self.base_url}) — manage secrets in /etc/fs-corporation/secrets.env"
            else:
                api_keys = self.list_api_keys(extra_refs)
                secrets_loc = str(secrets_file_path(self.data_dir))
            return {
                "mode": "http",
                "endpoint": self.base_url,
                "profiles": profiles,
                "presets": mp.get("presets", PROVIDER_PRESETS),
                "providers": mp.get("providers", sorted(ALL_PROVIDERS)),
                "thinking_levels": mp.get("thinking_levels", list(THINKING_LEVELS)),
                "assignments": ma,
                "usage": mu,
                "api_keys": api_keys,
                "secrets_file": secrets_loc,
            }
        c = self._get_company()
        profiles = c.list_model_profiles()
        extra_refs = [p.get("credential_ref") for p in profiles if p.get("credential_ref")]
        return {
            "mode": "direct",
            "endpoint": str(self.db_path),
            "profiles": profiles,
            "presets": PROVIDER_PRESETS,
            "providers": sorted(ALL_PROVIDERS),
            "thinking_levels": list(THINKING_LEVELS),
            "assignments": c.list_model_assignments(),
            "usage": c.token_usage_summary(limit=25),
            "api_keys": self.list_api_keys(extra_refs),
            "secrets_file": str(secrets_file_path(self.data_dir)),
        }

    def save_profile(self, payload: dict) -> dict:
        pid = str(payload.get("id") or payload.get("profile_id") or "").strip()
        if self.mode == "http":
            return self._http("POST", "/api/v1/model-profiles", payload, idem=self._idem(f"save-{pid}"))
        return {"profile": self._get_company().upsert_model_profile(self.actor, pid, payload)}

    def set_thinking_level(self, profile_id: str, level: str) -> dict:
        if self.mode == "http":
            return self._http(
                "POST",
                f"/api/v1/model-profiles/{urllib.request.quote(profile_id, safe='')}/thinking",
                {"thinking_level": level},
                idem=self._idem(f"think-{profile_id}"),
            )
        return {"profile": self._get_company().set_model_profile_thinking(self.actor, profile_id, level)}

    def set_spend_limit(self, profile_id: str, spend_limit_usd: str | float | None) -> dict:
        if self.mode == "http":
            return self._http(
                "POST",
                f"/api/v1/model-profiles/{urllib.request.quote(profile_id, safe='')}/spend-limit",
                {"spend_limit_usd": spend_limit_usd},
                idem=self._idem(f"limit-{profile_id}"),
            )
        return {"profile": self._get_company().set_model_profile_spend_limit(self.actor, profile_id, spend_limit_usd=spend_limit_usd)}

    def toggle_profile(self, profile_id: str, enabled: bool) -> dict:
        if self.mode == "http":
            return self._http(
                "POST",
                f"/api/v1/model-profiles/{urllib.request.quote(profile_id, safe='')}/toggle",
                {"enabled": bool(enabled)},
                idem=self._idem(f"toggle-{profile_id}"),
            )
        return {"profile": self._get_company().set_model_profile_enabled(self.actor, profile_id, bool(enabled))}

    def delete_profile(self, profile_id: str) -> dict:
        if self.mode == "http":
            return self._http(
                "DELETE",
                f"/api/v1/model-profiles/{urllib.request.quote(profile_id, safe='')}",
                idem=self._idem(f"del-{profile_id}"),
            )
        return self._get_company().delete_model_profile(self.actor, profile_id)

    def probe_profile(self, profile_id: str, live: bool = True) -> dict:
        if self.mode == "http":
            return self._http(
                "POST",
                f"/api/v1/model-profiles/{urllib.request.quote(profile_id, safe='')}/probe",
                {"live": bool(live)},
            )
        return self._get_company().probe_model_profile(profile_id, live=bool(live))

    def seed_defaults(self) -> dict:
        if self.mode == "http":
            return self._http("POST", "/api/v1/model-profiles/seed-defaults", {}, idem=self._idem("seed"))
        return self._get_company().seed_default_models(self.actor)

    def switch_default_model(self, profile_id: str) -> dict:
        return self.assign_role("company", "default", profile_id)

    def assign_role(self, scope_kind: str, scope_id: str, profile_id: str) -> dict:
        if self.mode == "http":
            return self._http(
                "POST",
                "/api/v1/model-assignments",
                {"scope_kind": scope_kind, "scope_id": scope_id, "profile_id": profile_id},
                idem=self._idem(f"assign-{scope_kind}-{scope_id}"),
            )
        return {"id": self._get_company().assign_model(self.actor, scope_kind, scope_id, profile_id)}

    def clear_role(self, scope_kind: str, scope_id: str) -> dict:
        if self.mode == "http":
            return self._http(
                "DELETE",
                f"/api/v1/model-assignments/{urllib.request.quote(scope_kind, safe='')}/{urllib.request.quote(scope_id, safe='')}",
                idem=self._idem(f"clear-{scope_kind}-{scope_id}"),
            )
        return self._get_company().unassign_model(self.actor, scope_kind, scope_id)

    def set_global_token_budget(self, budget_tokens: int) -> dict:
        val = int(budget_tokens)
        if val < 0:
            raise ValueError("Token budget must be >= 0 (0 = unlimited)")
        if self.mode == "http":
            return self._http(
                "PATCH",
                "/api/v1/settings",
                {"updates": {"FS_CORP_TOKEN_BUDGET": val}},
                idem=self._idem("tokbudget"),
            )
        return self._get_company().patch_company_settings(self.actor, {"FS_CORP_TOKEN_BUDGET": val})

    def auto_assign_roles(self, *, overwrite_existing: bool = False) -> dict:
        if self.mode == "http":
            res = self._http(
                "POST",
                "/api/v1/model-routing/auto-assign",
                {"overwrite_existing": bool(overwrite_existing)},
                idem=self._idem("autoassign"),
            )
            return res.get("result", res)
        return self._get_company().auto_assign_from_active_keys(
            self.actor, overwrite_existing=bool(overwrite_existing)
        )

    def api_connection_status(self) -> dict:
        load_local_secrets_into_env(self.data_dir)
        if self.mode == "http":
            return self._http("GET", "/api/v1/company/api-connection")
        from company.auto_bootstrap import api_connection_status

        return api_connection_status(self._get_company())

    def generate_workforce(self, *, include_dormant: bool = True) -> dict:
        load_local_secrets_into_env(self.data_dir)
        if self.mode == "http":
            res = self._http(
                "POST",
                "/api/v1/company/auto-generate-workforce",
                {"include_dormant": bool(include_dormant)},
                idem=self._idem("genworkforce"),
            )
            return res.get("result", res)
        from company.auto_bootstrap import generate_full_workforce

        return generate_full_workforce(
            self._get_company(), self.actor, include_dormant=bool(include_dormant)
        )

    def generate_workflow(
        self,
        *,
        goal: str = "",
        domain: str = "software",
        platform: str = "esp32",
        use_live_model: bool = True,
    ) -> dict:
        load_local_secrets_into_env(self.data_dir)
        if self.mode == "http":
            res = self._http(
                "POST",
                "/api/v1/company/auto-generate-workflow",
                {
                    "goal": goal,
                    "domain": domain,
                    "platform": platform,
                    "use_live_model": bool(use_live_model),
                },
                idem=self._idem("genworkflow"),
            )
            return res.get("result", res)
        from company.auto_bootstrap import generate_full_workflow

        return generate_full_workflow(
            self._get_company(),
            self.actor,
            goal=goal,
            domain=domain,
            platform=platform,
            use_live_model=bool(use_live_model),
        )


class ApiManagerWindow:
    """Refined dark native desktop window for API keys, models, thinking levels & token budgets.

    Uses `clam`-themed `ttk.Button` / `ttk.Checkbutton` / `ttk.Combobox` everywhere so macOS
    Aqua never overrides button backgrounds with bright white pills.
    """

    BG = "#0b1120"
    CARD = "#131d33"
    SURFACE = "#0f172a"
    ROW_ALT = "#16223b"
    BORDER = "#243452"
    INPUT_BORDER = "#334155"
    FG = "#f8fafc"
    MUTED = "#94a3b8"
    ACCENT = "#2563eb"
    ACCENT_HOVER = "#3b82f6"
    AURORA = "#34d399"
    INFO = "#38bdf8"
    AMBER = "#f59e0b"
    CRIMSON = "#fb7185"

    def __init__(self, backend: ApiManagerBackend, *, auto_close_ms: int | None = None):
        import tkinter as tk
        from tkinter import ttk

        self.tk = tk
        self.ttk = ttk
        self.backend = backend
        self.state: dict = {}
        self.selected_profile_id: str | None = None
        self._closing = False
        self._refresh_after_id: str | None = None
        self._auto_close_after_id: str | None = None
        self.ui_font = (
            "Helvetica Neue"
            if sys.platform == "darwin"
            else ("Segoe UI" if sys.platform.startswith("win") else "Helvetica")
        )

        self.root = tk.Tk()
        self.root.title(f"FS-Corporation API Manager {__version__}")
        self.root.geometry("980x740")
        self.root.minsize(880, 640)
        self.root.configure(bg=self.BG)

        # Ensure combobox dropdown popups also render dark with legible text
        self.root.option_add("*TCombobox*Listbox*Background", self.CARD)
        self.root.option_add("*TCombobox*Listbox*Foreground", self.FG)
        self.root.option_add("*TCombobox*Listbox*selectBackground", self.ACCENT)
        self.root.option_add("*TCombobox*Listbox*selectForeground", "#ffffff")
        self.root.option_add("*TCombobox*Listbox*Font", (self.ui_font, 10))

        self._configure_styles()
        self._build_ui()
        self.refresh_all()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        if sys.platform == "darwin":
            try:
                self.root.createcommand("tk::mac::Quit", self._on_close)
            except Exception:
                pass
        if auto_close_ms is not None:
            self._auto_close_after_id = self.root.after(auto_close_ms, self._on_close)
        else:
            self._schedule_auto_refresh()

    def _configure_styles(self) -> None:
        style = self.ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass

        f = self.ui_font

        # Override clam's default beige/gray bevels globally so every control stays dark & sharp
        style.configure(
            ".",
            background=self.BG,
            foreground=self.FG,
            fieldbackground=self.SURFACE,
            bordercolor=self.BORDER,
            lightcolor=self.BORDER,
            darkcolor=self.BORDER,
            focuscolor=self.BG,
            troughcolor=self.SURFACE,
            selectbackground=self.ACCENT,
            selectforeground="#ffffff",
            font=(f, 10),
        )

        # Buttons — clam draws full custom background/foreground on macOS, Windows & Linux
        style.configure(
            "Primary.TButton",
            background="#2563eb",
            foreground="#ffffff",
            bordercolor="#3b82f6",
            lightcolor="#2563eb",
            darkcolor="#1d4ed8",
            focuscolor="#2563eb",
            font=(f, 10, "bold"),
            borderwidth=1,
            relief="flat",
            padding=(12, 6),
        )
        style.map(
            "Primary.TButton",
            background=[("active", "#3b82f6"), ("pressed", "#1d4ed8"), ("disabled", "#1e3a5f")],
            bordercolor=[("active", "#60a5fa"), ("pressed", "#2563eb")],
            lightcolor=[("active", "#3b82f6"), ("pressed", "#1d4ed8")],
            darkcolor=[("active", "#2563eb"), ("pressed", "#1e40af")],
            foreground=[("disabled", "#94a3b8")],
        )

        style.configure(
            "Secondary.TButton",
            background="#1e293b",
            foreground="#f1f5f9",
            font=(f, 10),
            bordercolor="#334155",
            lightcolor="#1e293b",
            darkcolor="#1e293b",
            focuscolor="#1e293b",
            borderwidth=1,
            relief="flat",
            padding=(10, 6),
        )
        style.map(
            "Secondary.TButton",
            background=[("active", "#334155"), ("pressed", "#475569"), ("disabled", "#0f172a")],
            bordercolor=[("active", "#475569"), ("pressed", "#64748b")],
            lightcolor=[("active", "#334155"), ("pressed", "#475569")],
            darkcolor=[("active", "#334155"), ("pressed", "#475569")],
            foreground=[("disabled", "#64748b")],
        )

        style.configure(
            "Success.TButton",
            background="#059669",
            foreground="#ffffff",
            bordercolor="#10b981",
            lightcolor="#059669",
            darkcolor="#047857",
            focuscolor="#059669",
            font=(f, 10, "bold"),
            borderwidth=1,
            relief="flat",
            padding=(12, 6),
        )
        style.map(
            "Success.TButton",
            background=[("active", "#10b981"), ("pressed", "#047857"), ("disabled", "#064e3b")],
            bordercolor=[("active", "#34d399"), ("pressed", "#059669")],
            lightcolor=[("active", "#10b981"), ("pressed", "#047857")],
            darkcolor=[("active", "#059669"), ("pressed", "#065f46")],
            foreground=[("disabled", "#a7f3d0")],
        )

        style.configure(
            "Danger.TButton",
            background="#991b1b",
            foreground="#fee2e2",
            bordercolor="#b91c1c",
            lightcolor="#991b1b",
            darkcolor="#7f1d1d",
            focuscolor="#991b1b",
            font=(f, 10, "bold"),
            borderwidth=1,
            relief="flat",
            padding=(10, 6),
        )
        style.map(
            "Danger.TButton",
            background=[("active", "#b91c1c"), ("pressed", "#7f1d1d")],
            bordercolor=[("active", "#dc2626"), ("pressed", "#991b1b")],
            lightcolor=[("active", "#b91c1c"), ("pressed", "#7f1d1d")],
            darkcolor=[("active", "#991b1b"), ("pressed", "#6b1515")],
            foreground=[("disabled", "#fca5a5")],
        )

        style.configure(
            "Think.TButton",
            background="#1e293b",
            foreground="#cbd5e1",
            font=(f, 9, "bold"),
            bordercolor="#334155",
            lightcolor="#1e293b",
            darkcolor="#1e293b",
            focuscolor="#1e293b",
            borderwidth=1,
            relief="flat",
            padding=(9, 5),
        )
        style.map(
            "Think.TButton",
            background=[("active", "#334155"), ("pressed", "#475569")],
            bordercolor=[("active", "#475569")],
            lightcolor=[("active", "#334155")],
            darkcolor=[("active", "#334155")],
            foreground=[("active", "#ffffff")],
        )

        style.configure(
            "ThinkActive.TButton",
            background="#2563eb",
            foreground="#ffffff",
            font=(f, 9, "bold"),
            bordercolor="#60a5fa",
            lightcolor="#2563eb",
            darkcolor="#1d4ed8",
            focuscolor="#2563eb",
            borderwidth=1,
            relief="flat",
            padding=(9, 5),
        )
        style.map(
            "ThinkActive.TButton",
            background=[("active", "#3b82f6"), ("pressed", "#1d4ed8")],
            bordercolor=[("active", "#93c5fd")],
            lightcolor=[("active", "#3b82f6")],
            darkcolor=[("active", "#1d4ed8")],
            foreground=[("active", "#ffffff")],
        )

        # Notebook tabs
        style.configure(
            "Dark.TNotebook",
            background=self.BG,
            bordercolor=self.BORDER,
            lightcolor=self.BORDER,
            darkcolor=self.BORDER,
            focuscolor=self.BG,
            borderwidth=1,
            tabmargins=(0, 0, 0, 0),
        )
        style.configure(
            "Dark.TNotebook.Tab",
            background="#131d33",
            foreground="#94a3b8",
            bordercolor=self.BORDER,
            lightcolor="#131d33",
            darkcolor="#131d33",
            focuscolor="#1e293b",
            font=(f, 10, "bold"),
            padding=(16, 8),
            borderwidth=1,
        )
        style.map(
            "Dark.TNotebook.Tab",
            background=[("selected", "#1e293b"), ("active", "#192642")],
            lightcolor=[("selected", "#3b82f6"), ("active", "#192642")],
            darkcolor=[("selected", "#1e293b"), ("active", "#192642")],
            bordercolor=[("selected", "#3b82f6"), ("active", "#334155")],
            foreground=[("selected", "#ffffff"), ("active", "#e2e8f0")],
        )

        # Combobox
        style.configure(
            "Dark.TCombobox",
            fieldbackground=self.SURFACE,
            background="#1e293b",
            foreground=self.FG,
            arrowcolor="#e2e8f0",
            bordercolor=self.INPUT_BORDER,
            lightcolor=self.SURFACE,
            darkcolor=self.SURFACE,
            focuscolor=self.SURFACE,
            insertcolor=self.FG,
            selectbackground=self.SURFACE,
            selectforeground=self.FG,
            padding=(6, 4),
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", self.SURFACE), ("focus", "#0f1c38"), ("active", self.SURFACE)],
            foreground=[("readonly", self.FG), ("active", self.FG)],
            background=[("active", "#334155"), ("pressed", "#475569"), ("readonly", "#1e293b")],
            bordercolor=[("focus", "#3b82f6"), ("active", "#475569")],
            selectbackground=[("readonly", self.SURFACE)],
            selectforeground=[("readonly", self.FG)],
        )

        # Checkbutton
        style.configure(
            "Dark.TCheckbutton",
            background=self.CARD,
            foreground=self.FG,
            font=(f, 10),
            indicatorbackground=self.SURFACE,
            indicatorforeground="#ffffff",
            bordercolor=self.INPUT_BORDER,
            lightcolor=self.CARD,
            darkcolor=self.CARD,
            focuscolor=self.CARD,
            borderwidth=0,
        )
        style.map(
            "Dark.TCheckbutton",
            background=[("active", self.CARD)],
            foreground=[("active", "#ffffff")],
            indicatorbackground=[("selected", "#2563eb"), ("active", "#1e293b")],
            indicatorforeground=[("selected", "#ffffff")],
        )

        # Treeview & Scrollbar
        style.configure(
            "Dark.Treeview",
            background=self.CARD,
            fieldbackground=self.CARD,
            foreground=self.FG,
            rowheight=28,
            borderwidth=1,
            bordercolor=self.BORDER,
            lightcolor=self.CARD,
            darkcolor=self.CARD,
            font=(f, 10),
        )
        style.configure(
            "Dark.Treeview.Heading",
            background="#1a2744",
            foreground="#e2e8f0",
            bordercolor=self.BORDER,
            lightcolor="#1a2744",
            darkcolor="#1a2744",
            font=(f, 9, "bold"),
            relief="flat",
            borderwidth=1,
            padding=(6, 6),
        )
        style.map(
            "Dark.Treeview.Heading",
            background=[("active", "#24355a")],
        )
        style.map(
            "Dark.Treeview",
            background=[("selected", "#1d4ed8")],
            foreground=[("selected", "#ffffff")],
        )

        style.configure(
            "Dark.Vertical.TScrollbar",
            background="#1e293b",
            troughcolor=self.SURFACE,
            bordercolor=self.SURFACE,
            lightcolor="#1e293b",
            darkcolor="#1e293b",
            arrowcolor="#94a3b8",
            relief="flat",
        )
        style.map(
            "Dark.Vertical.TScrollbar",
            background=[("active", "#334155"), ("pressed", "#475569")],
        )

    def _btn(self, parent, text: str, command, *, variant: str = "secondary"):
        style_map = {
            "primary": "Primary.TButton",
            "secondary": "Secondary.TButton",
            "success": "Success.TButton",
            "danger": "Danger.TButton",
        }
        return self.ttk.Button(
            parent,
            text=text,
            command=command,
            style=style_map.get(variant, "Secondary.TButton"),
            cursor="hand2",
        )

    def _entry(self, parent, var, *, width: int | None = None, show: str = ""):
        kwargs = {
            "textvariable": var,
            "bg": self.SURFACE,
            "fg": self.FG,
            "insertbackground": self.FG,
            "selectbackground": self.ACCENT,
            "selectforeground": "#ffffff",
            "relief": "flat",
            "highlightthickness": 1,
            "highlightbackground": self.INPUT_BORDER,
            "highlightcolor": "#3b82f6",
            "font": (self.ui_font, 10),
        }
        if width is not None:
            kwargs["width"] = width
        if show:
            kwargs["show"] = show
        return self.tk.Entry(parent, **kwargs)

    def _scrolled_tree(self, parent, columns, headings, *, height: int = 10):
        wrap = self.tk.Frame(parent, bg=self.BORDER, padx=1, pady=1)
        tree = self.ttk.Treeview(
            wrap,
            columns=columns,
            show="headings",
            style="Dark.Treeview",
            height=height,
        )
        vsb = self.ttk.Scrollbar(wrap, orient="vertical", command=tree.yview, style="Dark.Vertical.TScrollbar")
        tree.configure(yscrollcommand=vsb.set)
        for cid, label, width in headings:
            tree.heading(cid, text=label)
            tree.column(cid, width=width, anchor="w", minwidth=50)
        tree.tag_configure("odd", background=self.ROW_ALT)
        tree.tag_configure("even", background=self.CARD)
        tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        return wrap, tree

    def _build_ui(self) -> None:
        tk = self.tk
        ttk = self.ttk
        f = self.ui_font

        # ---- Header ----
        hdr = tk.Frame(self.root, bg=self.BG, padx=18, pady=12)
        hdr.pack(fill="x")
        left = tk.Frame(hdr, bg=self.BG)
        left.pack(side="left", fill="x", expand=True)
        tk.Label(
            left,
            text="FS-CORPORATION · API MANAGER",
            font=(f, 14, "bold"),
            fg=self.FG,
            bg=self.BG,
            anchor="w",
        ).pack(fill="x")
        self.conn_var = tk.StringVar(value="Connecting…")
        tk.Label(left, textvariable=self.conn_var, font=(f, 9), fg=self.MUTED, bg=self.BG, anchor="w").pack(fill="x", pady=(2, 0))

        right_hdr = tk.Frame(hdr, bg=self.BG)
        right_hdr.pack(side="right")
        self._btn(right_hdr, "Generate Workforce", self._generate_workforce_clicked, variant="success").pack(side="left", padx=(0, 6))
        self._btn(right_hdr, "Auto-Assign", lambda: self._auto_assign_clicked(False), variant="primary").pack(side="left", padx=(0, 6))
        self._btn(right_hdr, "+ API Key", lambda: self.notebook.select(self.tab_keys), variant="secondary").pack(side="left", padx=(0, 6))
        self._btn(right_hdr, "Refresh", self.refresh_all, variant="secondary").pack(side="left")

        # ---- Quick Switch + Thinking + Token Budget Card ----
        strip = tk.Frame(self.root, bg=self.CARD, padx=14, pady=12, highlightbackground=self.BORDER, highlightthickness=1)
        strip.pack(fill="x", padx=18, pady=(0, 8))

        row1 = tk.Frame(strip, bg=self.CARD)
        row1.pack(fill="x", pady=(0, 10))
        tk.Label(row1, text="Default Model:", fg=self.MUTED, bg=self.CARD, font=(f, 10, "bold")).pack(side="left")
        self.quick_model_var = tk.StringVar()
        self.quick_model_cb = ttk.Combobox(row1, textvariable=self.quick_model_var, state="readonly", width=22, style="Dark.TCombobox")
        self.quick_model_cb.pack(side="left", padx=(8, 8))
        self._btn(row1, "Switch Default", self._quick_switch_default, variant="primary").pack(side="left", padx=(0, 18))

        tk.Label(row1, text="Thinking:", fg=self.MUTED, bg=self.CARD, font=(f, 10, "bold")).pack(side="left", padx=(0, 6))
        self.think_buttons: dict[str, ttk.Button] = {}
        for lvl in THINKING_LEVELS:
            b = ttk.Button(
                row1,
                text=lvl.capitalize(),
                command=lambda lv=lvl: self._quick_set_thinking(lv),
                style="Think.TButton",
                cursor="hand2",
            )
            b.pack(side="left", padx=2)
            self.think_buttons[lvl] = b

        row2 = tk.Frame(strip, bg=self.CARD)
        row2.pack(fill="x")
        self.budget_label_var = tk.StringVar(value="Tokens used: 0 · Budget: Unlimited · Billed: $0.00")
        tk.Label(row2, textvariable=self.budget_label_var, fg=self.FG, bg=self.CARD, font=(f, 10), anchor="w").pack(side="left", fill="x", expand=True)
        tk.Label(row2, text="Global Limit:", fg=self.MUTED, bg=self.CARD, font=(f, 9, "bold")).pack(side="left", padx=(8, 6))
        self.global_budget_var = tk.StringVar(value="0")
        self._entry(row2, self.global_budget_var, width=11).pack(side="left", padx=(0, 8), ipady=3)
        self._btn(row2, "Save Limit", self._save_global_budget, variant="secondary").pack(side="left")

        self.budget_canvas = tk.Canvas(strip, height=10, bg=self.SURFACE, highlightthickness=1, highlightbackground=self.BORDER)
        self.budget_canvas.pack(fill="x", pady=(10, 0))

        # ---- Status Strip ----
        self.status_var = tk.StringVar(value="Ready. Manage API keys in the API Keys tab — keys save to owner-only 0600 secrets.env.")
        self.status_label = tk.Label(self.root, textvariable=self.status_var, fg=self.AURORA, bg=self.BG, font=(f, 9), anchor="w", padx=18)
        self.status_label.pack(fill="x", pady=(0, 6))

        # ---- Main Notebook Tabs ----
        self.notebook = ttk.Notebook(self.root, style="Dark.TNotebook")
        self.notebook.pack(fill="both", expand=True, padx=18, pady=(0, 16))

        self.tab_models = tk.Frame(self.notebook, bg=self.BG, padx=6, pady=10)
        self.tab_keys = tk.Frame(self.notebook, bg=self.BG, padx=6, pady=10)
        self.tab_editor = tk.Frame(self.notebook, bg=self.BG, padx=6, pady=10)
        self.tab_usage = tk.Frame(self.notebook, bg=self.BG, padx=6, pady=10)
        self.notebook.add(self.tab_models, text="  Models & Switcher  ")
        self.notebook.add(self.tab_keys, text="  API Keys  ")
        self.notebook.add(self.tab_editor, text="  Add / Edit Model  ")
        self.notebook.add(self.tab_usage, text="  Token Usage & Roles  ")

        self._build_models_tab()
        self._build_keys_tab()
        self._build_editor_tab()
        self._build_usage_tab()

    def _build_models_tab(self) -> None:
        tk = self.tk
        ttk = self.ttk
        f = self.ui_font

        cols = ("id", "provider", "model", "thinking", "enabled", "key", "usage", "cost")
        headings = [
            ("id", "Profile ID", 138),
            ("provider", "Provider", 95),
            ("model", "Model ID", 175),
            ("thinking", "Thinking", 72),
            ("enabled", "State", 68),
            ("key", "API Key Status", 150),
            ("usage", "Tokens / Limit", 112),
            ("cost", "Billed", 68),
        ]
        wrap, self.models_tree = self._scrolled_tree(self.tab_models, cols, headings, height=11)
        wrap.pack(fill="both", expand=True)
        self.models_tree.bind("<<TreeviewSelect>>", self._on_model_select)
        self.models_tree.bind("<Double-1>", lambda _e: self._edit_selected())

        actions = tk.Frame(self.tab_models, bg=self.BG, pady=10)
        actions.pack(fill="x")
        self._btn(actions, "Set as Default", self._set_selected_default, variant="primary").pack(side="left", padx=(0, 6))
        self._btn(actions, "Edit / Set Key", self._edit_selected, variant="secondary").pack(side="left", padx=(0, 6))
        self._btn(actions, "Test Live", self._probe_selected, variant="success").pack(side="left", padx=(0, 6))
        self._btn(actions, "Enable / Disable", self._toggle_selected, variant="secondary").pack(side="left", padx=(0, 6))
        self._btn(actions, "Seed Starters", self._seed_defaults, variant="secondary").pack(side="left", padx=(0, 6))
        self._btn(actions, "Delete", self._delete_selected, variant="danger").pack(side="right")

        assign_row = tk.Frame(self.tab_models, bg=self.CARD, padx=12, pady=10, highlightbackground=self.BORDER, highlightthickness=1)
        assign_row.pack(fill="x", pady=(2, 0))
        tk.Label(assign_row, text="Assign Selected Model to Role:", fg=self.MUTED, bg=self.CARD, font=(f, 9, "bold")).pack(side="left")
        self.role_pick_var = tk.StringVar()
        self.role_pick_cb = ttk.Combobox(assign_row, textvariable=self.role_pick_var, state="readonly", width=40, style="Dark.TCombobox")
        self.role_pick_cb.pack(side="left", padx=10, fill="x", expand=True)
        self._btn(assign_row, "Assign Role", self._assign_selected_to_role, variant="primary").pack(side="left", padx=(0, 6))
        self._btn(assign_row, "Clear Pin", self._clear_picked_role, variant="secondary").pack(side="left")

    def _build_keys_tab(self) -> None:
        tk = self.tk
        ttk = self.ttk
        f = self.ui_font

        info = tk.Frame(self.tab_keys, bg=self.CARD, padx=12, pady=10, highlightbackground=self.BORDER, highlightthickness=1)
        info.pack(fill="x", pady=(0, 10))
        tk.Label(
            info,
            text="Local API Key Vault (owner-only 0600 secrets.env)",
            fg=self.FG,
            bg=self.CARD,
            font=(f, 10, "bold"),
            anchor="w",
        ).pack(fill="x")
        self.vault_path_var = tk.StringVar(value="Keys stay out of SQLite, browser state, and logs — hot-reloaded live by FS-Corporation.")
        tk.Label(info, textvariable=self.vault_path_var, fg=self.MUTED, bg=self.CARD, font=(f, 9), anchor="w").pack(fill="x", pady=(2, 0))

        form = tk.Frame(self.tab_keys, bg=self.CARD, padx=14, pady=12, highlightbackground=self.BORDER, highlightthickness=1)
        form.pack(fill="x", pady=(0, 10))
        form.columnconfigure(1, weight=1)

        tk.Label(form, text="Key Name (Env Var):", fg=self.MUTED, bg=self.CARD, font=(f, 9, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 10), pady=4)
        self.key_name_var = tk.StringVar(value="GEMINI_API_KEY")
        known_names = [k for k, _, _ in KNOWN_PROVIDER_KEYS]
        self.key_name_cb = ttk.Combobox(form, textvariable=self.key_name_var, values=known_names, width=30, style="Dark.TCombobox")
        self.key_name_cb.grid(row=0, column=1, sticky="ew", pady=4)

        tk.Label(form, text="API Key Secret:", fg=self.MUTED, bg=self.CARD, font=(f, 9, "bold")).grid(row=1, column=0, sticky="w", padx=(0, 10), pady=4)
        val_row = tk.Frame(form, bg=self.CARD)
        val_row.grid(row=1, column=1, sticky="ew", pady=4)
        self.key_value_var = tk.StringVar()
        self._key_hidden = True
        self.key_value_entry = self._entry(val_row, self.key_value_var, show="•")
        self.key_value_entry.pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 6))
        self.key_toggle_btn = self._btn(val_row, "Show", self._toggle_key_visibility, variant="secondary")
        self.key_toggle_btn.pack(side="left", padx=(0, 6))
        self._btn(val_row, "Paste", self._paste_key_from_clipboard, variant="secondary").pack(side="left")

        self.auto_assign_on_save = tk.BooleanVar(value=True)
        opt_row = tk.Frame(form, bg=self.CARD)
        opt_row.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Checkbutton(
            opt_row,
            text="Automatically create models & assign company/department roles when saving a key (zero typing)",
            variable=self.auto_assign_on_save,
            style="Dark.TCheckbutton",
            cursor="hand2",
        ).pack(side="left")

        btn_row = tk.Frame(form, bg=self.CARD)
        btn_row.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self._btn(btn_row, "Save API Key", self._save_api_key_clicked, variant="success").pack(side="left", padx=(0, 8))
        self._btn(btn_row, "Test Key Live", self._test_api_key_clicked, variant="primary").pack(side="left", padx=(0, 8))
        self._btn(btn_row, "Auto-Assign Roles", lambda: self._auto_assign_clicked(False), variant="secondary").pack(side="left", padx=(0, 8))
        self._btn(btn_row, "Generate Workforce", self._generate_workforce_clicked, variant="secondary").pack(side="left", padx=(0, 8))
        self._btn(btn_row, "Remove Key", self._delete_api_key_clicked, variant="danger").pack(side="right")

        cols = ("name", "provider", "status", "masked")
        headings = [
            ("name", "Environment Variable", 210),
            ("provider", "Provider", 200),
            ("status", "Status / Source", 180),
            ("masked", "Masked Key Preview", 220),
        ]
        wrap, self.keys_tree = self._scrolled_tree(self.tab_keys, cols, headings, height=9)
        wrap.pack(fill="both", expand=True)
        self.keys_tree.bind("<<TreeviewSelect>>", self._on_key_row_select)

    def _build_editor_tab(self) -> None:
        tk = self.tk
        ttk = self.ttk
        f = self.ui_font

        preset_bar = tk.Frame(self.tab_editor, bg=self.CARD, padx=12, pady=9, highlightbackground=self.BORDER, highlightthickness=1)
        preset_bar.pack(fill="x", pady=(0, 10))
        tk.Label(preset_bar, text="Quick Preset:", fg=self.MUTED, bg=self.CARD, font=(f, 9, "bold")).pack(side="left")
        self.preset_var = tk.StringVar()
        self.preset_cb = ttk.Combobox(preset_bar, textvariable=self.preset_var, state="readonly", width=40, style="Dark.TCombobox")
        self.preset_cb.pack(side="left", padx=10, fill="x", expand=True)
        self._btn(preset_bar, "Load Preset", self._apply_selected_preset, variant="secondary").pack(side="left")

        form = tk.Frame(self.tab_editor, bg=self.CARD, padx=14, pady=12, highlightbackground=self.BORDER, highlightthickness=1)
        form.pack(fill="both", expand=True)
        form.columnconfigure(0, weight=1)
        form.columnconfigure(1, weight=1)

        self.ed_vars = {
            "id": tk.StringVar(),
            "provider": tk.StringVar(value="gemini"),
            "model": tk.StringVar(value="gemini-3.8-flash"),
            "thinking_level": tk.StringVar(value="high"),
            "base_url": tk.StringVar(value="https://generativelanguage.googleapis.com/v1beta"),
            "credential_ref": tk.StringVar(value="GEMINI_API_KEY"),
            "inline_api_key": tk.StringVar(),
            "spend_limit_usd": tk.StringVar(value=""),
            "token_budget": tk.StringVar(value="0"),
            "cents_per_1k_tokens": tk.StringVar(value="0"),
            "max_tokens": tk.StringVar(value="2048"),
            "capabilities": tk.StringVar(value="text, code_review, code_generation, reasoning, tool_use"),
        }
        self.ed_enabled = tk.BooleanVar(value=True)
        self.ed_data = {
            "public": tk.BooleanVar(value=True),
            "internal": tk.BooleanVar(value=True),
            "restricted": tk.BooleanVar(value=False),
        }

        def add_field(r: int, c: int, title: str, widget, *, columnspan: int = 1) -> None:
            tk.Label(form, text=title, fg=self.MUTED, bg=self.CARD, font=(f, 9, "bold"), anchor="w").grid(
                row=r * 2, column=c, columnspan=columnspan, sticky="w", padx=6, pady=(4, 2)
            )
            widget.grid(
                row=r * 2 + 1, column=c, columnspan=columnspan, sticky="ew", padx=6, pady=(0, 6)
            )

        add_field(0, 0, "Profile ID", self._entry(form, self.ed_vars["id"]))
        self.ed_provider_cb = ttk.Combobox(
            form,
            textvariable=self.ed_vars["provider"],
            values=sorted(ALL_PROVIDERS),
            state="readonly",
            style="Dark.TCombobox",
        )
        self.ed_provider_cb.bind("<<ComboboxSelected>>", self._on_editor_provider_changed)
        add_field(0, 1, "Provider Protocol", self.ed_provider_cb)

        model_box = tk.Frame(form, bg=self.CARD)
        self.ed_model_cb = ttk.Combobox(model_box, textvariable=self.ed_vars["model"], style="Dark.TCombobox")
        self.ed_model_cb.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self._btn(model_box, "Fetch Live Models", self._fetch_live_models, variant="secondary").pack(side="left")
        add_field(1, 0, "Model ID (type or fetch live from provider)", model_box)

        self.ed_think_cb = ttk.Combobox(
            form,
            textvariable=self.ed_vars["thinking_level"],
            values=list(THINKING_LEVELS),
            state="readonly",
            style="Dark.TCombobox",
        )
        add_field(1, 1, "Thinking Level (off / low / medium / high / max)", self.ed_think_cb)

        add_field(2, 0, "API Base URL (HTTPS or loopback HTTP)", self._entry(form, self.ed_vars["base_url"]))
        add_field(2, 1, "Credential Env Var Name (e.g. GEMINI_API_KEY)", self._entry(form, self.ed_vars["credential_ref"]))

        inline_box = tk.Frame(form, bg=self.CARD)
        self._ed_key_hidden = True
        self.ed_inline_key_entry = self._entry(inline_box, self.ed_vars["inline_api_key"], show="•")
        self.ed_inline_key_entry.pack(side="left", fill="x", expand=True, ipady=3, padx=(0, 6))
        self.ed_key_toggle_btn = self._btn(inline_box, "Show", self._toggle_editor_key_visibility, variant="secondary")
        self.ed_key_toggle_btn.pack(side="left")
        add_field(
            3,
            0,
            "API Key (optional — paste to save directly into local 0600 secrets.env vault; leave blank to keep existing)",
            inline_box,
            columnspan=2,
        )

        add_field(4, 0, "Dollar Usage Limit ($ USD, blank = unlimited)", self._entry(form, self.ed_vars["spend_limit_usd"]))
        add_field(4, 1, "Rate (USD cents / 1k tokens)", self._entry(form, self.ed_vars["cents_per_1k_tokens"]))

        add_field(5, 0, "Profile Token Limit (0 = unlimited)", self._entry(form, self.ed_vars["token_budget"]))
        add_field(5, 1, "Max Output Tokens", self._entry(form, self.ed_vars["max_tokens"]))
        add_field(6, 0, "Capabilities (comma-separated)", self._entry(form, self.ed_vars["capabilities"]), columnspan=2)

        flags = tk.Frame(form, bg=self.CARD)
        flags.grid(row=14, column=0, columnspan=2, sticky="ew", padx=6, pady=(6, 10))
        tk.Label(flags, text="Allowed Data:", fg=self.MUTED, bg=self.CARD, font=(f, 9, "bold")).pack(side="left", padx=(0, 8))
        for cls_name, var in self.ed_data.items():
            ttk.Checkbutton(flags, text=cls_name, variable=var, style="Dark.TCheckbutton", cursor="hand2").pack(side="left", padx=6)
        ttk.Checkbutton(flags, text="Enabled", variable=self.ed_enabled, style="Dark.TCheckbutton", cursor="hand2").pack(side="right")

        btns = tk.Frame(form, bg=self.CARD)
        btns.grid(row=13, column=0, columnspan=2, sticky="ew", padx=6)
        self._btn(btns, "Save Model Profile", self._save_editor_profile, variant="primary").pack(side="left", padx=(0, 8))
        self._btn(btns, "Clear Form", self._clear_editor, variant="secondary").pack(side="left")

    def _build_usage_tab(self) -> None:
        tk = self.tk
        f = self.ui_font

        tk.Label(
            self.tab_usage,
            text="Per-Model Token Usage & Budget (Persisted billed_costs)",
            fg=self.FG,
            bg=self.BG,
            font=(f, 10, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        ucols = ("profile", "thinking", "calls", "used", "budget", "remaining", "util", "cost")
        uheadings = [
            ("profile", "Profile", 150),
            ("thinking", "Thinking", 72),
            ("calls", "Calls", 58),
            ("used", "Used", 90),
            ("budget", "Limit", 90),
            ("remaining", "Remaining", 95),
            ("util", "Util %", 72),
            ("cost", "Billed", 78),
        ]
        uwrap, self.usage_tree = self._scrolled_tree(self.tab_usage, ucols, uheadings, height=7)
        uwrap.pack(fill="x", pady=(0, 12))

        tk.Label(
            self.tab_usage,
            text="Active Role Assignments",
            fg=self.FG,
            bg=self.BG,
            font=(f, 10, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        rcols = ("scope", "role", "dept", "effective", "source")
        rheadings = [
            ("scope", "Scope", 88),
            ("role", "Role", 230),
            ("dept", "Department", 145),
            ("effective", "Effective Agent API", 170),
            ("source", "Source", 120),
        ]
        rwrap, self.roles_tree = self._scrolled_tree(self.tab_usage, rcols, rheadings, height=8)
        rwrap.pack(fill="both", expand=True)

    # ---- Visual helpers ----

    def _set_status(self, text: str, *, error: bool = False, info: bool = False) -> None:
        self.status_var.set(text)
        color = self.CRIMSON if error else (self.INFO if info else self.AURORA)
        self.status_label.configure(fg=color)

    def _update_budget_bar(self, usage: dict) -> None:
        used = int(usage.get("total_tokens_used") or 0)
        budget = int(usage.get("global_token_budget") or 0)
        cost = int(usage.get("total_cost_cents") or 0)
        calls = int(usage.get("total_calls") or 0)
        self.global_budget_var.set(str(budget))
        if budget > 0:
            pct = min(100.0, (used * 100.0) / budget)
            rem = max(0, budget - used)
            state_lbl = "EXHAUSTED" if used >= budget else f"{pct:.1f}%"
            self.budget_label_var.set(
                f"Tokens: {format_tokens(used)} / {format_tokens(budget)} ({state_lbl}, {format_tokens(rem)} left) · Calls: {calls} · Billed: {format_usd_cents(cost)}"
            )
            fill = self.CRIMSON if pct >= 95 else (self.AMBER if pct >= 75 else self.AURORA)
        else:
            pct = 0.0
            self.budget_label_var.set(
                f"Tokens used: {format_tokens(used)} · Budget: Unlimited · Calls: {calls} · Billed: {format_usd_cents(cost)}"
            )
            fill = self.ACCENT

        self.budget_canvas.delete("all")
        width = max(320, self.budget_canvas.winfo_width() or 860)
        self.budget_canvas.create_rectangle(0, 0, width, 10, fill=self.SURFACE, outline="")
        if pct > 0:
            self.budget_canvas.create_rectangle(0, 0, max(6, int(width * pct / 100.0)), 10, fill=fill, outline="")

    def _highlight_thinking_buttons(self, level: str) -> None:
        for lvl, btn in self.think_buttons.items():
            btn.configure(style="ThinkActive.TButton" if lvl == level else "Think.TButton")

    # ---- Data Refresh ----

    def refresh_all(self) -> None:
        try:
            snap = self.backend.snapshot()
        except Exception as exc:
            self._set_status(f"Refresh failed: {exc}", error=True)
            return
        self.state = snap
        mode_lbl = f"Live API ({snap['endpoint']})" if snap["mode"] == "http" else f"Local DB ({snap['endpoint']})"
        keys_configured = sum(1 for k in snap.get("api_keys", []) if k.get("configured"))
        self.conn_var.set(f"v{__version__} · {mode_lbl} · {keys_configured} API key(s) configured")
        self.vault_path_var.set(f"Vault file: {snap.get('secrets_file', '')} (0600, never stored in SQLite/browser/logs; hot-reloads live)")

        profiles = snap.get("profiles", [])
        usage = snap.get("usage", {})
        usage_by_id = {u["profile_id"]: u for u in usage.get("by_profile", [])}
        keys_by_name = {k["name"]: k for k in snap.get("api_keys", [])}
        active_default = usage.get("active_default_profile_id") or ""

        # Quick-switch combobox
        ids = [p["id"] for p in profiles]
        self.quick_model_cb["values"] = ids
        if active_default in ids:
            self.quick_model_var.set(active_default)
        elif ids and self.quick_model_var.get() not in ids:
            self.quick_model_var.set(ids[0])

        focus_id = self.selected_profile_id or self.quick_model_var.get()
        focus_prof = next((p for p in profiles if p["id"] == focus_id), None)
        self._highlight_thinking_buttons((focus_prof or {}).get("thinking_level", "off"))

        # Presets combobox
        presets = snap.get("presets", [])
        self.preset_cb["values"] = [f"{p['id']} — {p['label']}" for p in presets]
        if presets and not self.preset_var.get():
            self.preset_var.set(f"{presets[0]['id']} — {presets[0]['label']}")

        # Models Treeview
        self.models_tree.delete(*self.models_tree.get_children())
        for idx, p in enumerate(profiles):
            b = p.get("body", {})
            u = usage_by_id.get(p["id"], {})
            used = int(u.get("tokens_used") or 0)
            bud = int(p.get("token_budget") or 0)
            usage_str = f"{format_tokens(used)} / {format_tokens(bud) if bud > 0 else '∞'}"
            cref = p.get("credential_ref")
            kmeta = keys_by_name.get(cref or "")
            if cref and p.get("credential_configured"):
                src = (kmeta or {}).get("source", "env")
                key_str = f"✓ {cref} ({src})"
            elif cref:
                key_str = f"✗ {cref} (missing)"
            else:
                key_str = "mock" if b.get("provider") == "mock" else "keyless local"
            marker = "★ " if p["id"] == active_default else ""
            lim_cents = int(p.get("spend_limit_cents") or 0)
            cost_str = format_usd_cents(u.get("cost_cents"))
            if lim_cents > 0:
                cost_str = f"{cost_str} / {format_usd_cents(lim_cents)}"
                if u.get("spend_limit_exceeded"):
                    cost_str += " (CAP)"
            self.models_tree.insert(
                "",
                "end",
                iid=p["id"],
                tags=("odd" if idx % 2 else "even",),
                values=(
                    marker + p["id"],
                    b.get("provider", ""),
                    b.get("model", ""),
                    p.get("thinking_level", "off"),
                    "enabled" if p.get("enabled") else "disabled",
                    key_str,
                    usage_str,
                    cost_str,
                ),
            )
        if self.selected_profile_id and self.selected_profile_id in ids:
            self.models_tree.selection_set(self.selected_profile_id)

        # API Keys Treeview
        self.keys_tree.delete(*self.keys_tree.get_children())
        key_names: list[str] = []
        for idx, k in enumerate(snap.get("api_keys", [])):
            key_names.append(k["name"])
            if k["source"] == "vault":
                status_str = "✓ Configured (vault)"
            elif k["source"] == "host_env":
                status_str = "✓ Configured (host env)"
            elif k.get("configured"):
                status_str = f"✓ Configured ({k.get('source', 'server')})"
            else:
                status_str = "— Not configured"
            self.keys_tree.insert(
                "",
                "end",
                iid=k["name"],
                tags=("odd" if idx % 2 else "even",),
                values=(k["name"], k["label"], status_str, k["masked"] or "—"),
            )
        if key_names:
            self.key_name_cb["values"] = key_names

        # Roles & Usage
        roles = (snap.get("assignments") or {}).get("roles", [])
        role_labels = [f"{r['scope_kind']}:{r['scope_id']} — {r['label']}" for r in roles]
        self.role_pick_cb["values"] = role_labels
        if role_labels and not self.role_pick_var.get():
            self.role_pick_var.set(role_labels[0])

        self.usage_tree.delete(*self.usage_tree.get_children())
        for idx, u in enumerate(usage.get("by_profile", [])):
            bud = int(u.get("token_budget") or 0)
            self.usage_tree.insert(
                "",
                "end",
                tags=("odd" if idx % 2 else "even",),
                values=(
                    u["profile_id"],
                    u.get("thinking_level", "off"),
                    u.get("call_count", 0),
                    format_tokens(u.get("tokens_used", 0)),
                    format_tokens(bud) if bud > 0 else "∞",
                    format_tokens(u["tokens_remaining"]) if u.get("tokens_remaining") is not None else "∞",
                    f"{u['utilization_pct']:.1f}%" if u.get("utilization_pct") is not None else "—",
                    format_usd_cents(u.get("cost_cents")),
                ),
            )

        self.roles_tree.delete(*self.roles_tree.get_children())
        for idx, r in enumerate(roles):
            eff = r.get("effective_profile_id") or "unassigned"
            src = (
                "direct pin"
                if r.get("direct_profile_id") == r.get("effective_profile_id") and eff != "unassigned"
                else r.get("inherited_from", "")
            )
            self.roles_tree.insert(
                "",
                "end",
                tags=("odd" if idx % 2 else "even",),
                values=(r["scope_kind"], r["label"], r.get("department_name", ""), eff, src),
            )

        self._update_budget_bar(usage)

    # ---- API Key Tab Handlers ----

    def _toggle_key_visibility(self) -> None:
        self._key_hidden = not self._key_hidden
        self.key_value_entry.configure(show="•" if self._key_hidden else "")
        self.key_toggle_btn.configure(text="Show" if self._key_hidden else "Hide")

    def _toggle_editor_key_visibility(self) -> None:
        self._ed_key_hidden = not self._ed_key_hidden
        self.ed_inline_key_entry.configure(show="•" if self._ed_key_hidden else "")
        self.ed_key_toggle_btn.configure(text="Show" if self._ed_key_hidden else "Hide")

    def _paste_key_from_clipboard(self) -> None:
        try:
            clip = self.root.clipboard_get().strip()
            if clip:
                self.key_value_var.set(clip)
                self._set_status("Pasted value into API Key field. Click Save API Key to store in 0600 vault.", info=True)
        except Exception as exc:
            self._set_status(f"Clipboard unavailable: {exc}", error=True)

    def _on_key_row_select(self, _event=None) -> None:
        sel = self.keys_tree.selection()
        if sel:
            self.key_name_var.set(sel[0])

    def _save_api_key_clicked(self) -> None:
        name = self.key_name_var.get().strip()
        val = self.key_value_var.get().strip()
        if not name or not val:
            self._set_status("Enter both a Key Name (e.g. GEMINI_API_KEY) and API Key secret.", error=True)
            return
        try:
            res = self.backend.save_api_key(name, val)
            self.key_value_var.set("")
            extra_msg = ""
            if self.auto_assign_on_save.get():
                try:
                    auto = self.backend.auto_assign_roles(overwrite_existing=False)
                    if auto.get("ok"):
                        extra_msg = f" · {auto.get('detail', 'Auto-assigned roles.')}"
                except Exception as auto_exc:
                    extra_msg = f" · (auto-assign note: {auto_exc})"
            self._set_status(f"Saved {res['name']} ({res['masked']}) to local 0600 vault.{extra_msg}")
            self.refresh_all()
        except Exception as exc:
            self._set_status(f"Failed to save key: {exc}", error=True)

    def _auto_assign_clicked(self, overwrite_existing: bool = False) -> None:
        self._set_status("Detecting active API keys and auto-assigning models to roles…", info=True)
        self.root.update_idletasks()
        try:
            res = self.backend.auto_assign_roles(overwrite_existing=overwrite_existing)
            if res.get("ok"):
                self._set_status(f"✓ {res.get('detail', 'Roles auto-assigned.')}")
            else:
                self._set_status(res.get("detail", "No active provider API keys found."), error=True)
            self.refresh_all()
        except Exception as exc:
            self._set_status(f"Auto-assign failed: {exc}", error=True)

    def _generate_workforce_clicked(self) -> None:
        self._set_status("Checking API connection and staffing full 14-department workforce…", info=True)
        self.root.update_idletasks()
        try:
            res = self.backend.generate_workforce(include_dormant=True)
            if res.get("ok"):
                self._set_status(f"✓ {res.get('detail', 'Full workforce generated.')}")
            else:
                self._set_status(res.get("detail", "Workforce generation failed."), error=True)
            self.refresh_all()
        except Exception as exc:
            self._set_status(f"Generate Workforce blocked: {exc}", error=True)

    def _delete_api_key_clicked(self) -> None:
        name = self.key_name_var.get().strip()
        if not name:
            return
        try:
            removed = self.backend.delete_api_key(name)
            if removed:
                self._set_status(f"Removed {name} from local vault.")
            else:
                self._set_status(f"{name} was not stored in the local vault (check host shell env if still shown).", info=True)
            self.refresh_all()
        except Exception as exc:
            self._set_status(f"Remove failed: {exc}", error=True)

    def _test_api_key_clicked(self) -> None:
        name = self.key_name_var.get().strip()
        if not name:
            self._set_status("Select or enter a Key Name first.", error=True)
            return
        self._set_status(f"Testing {name} live against provider API…", info=True)
        self.root.update_idletasks()
        try:
            res = self.backend.test_api_key(name)
            if res.get("ok"):
                sample = ", ".join(res.get("sample_models", [])[:3])
                self._set_status(
                    f"✓ {res['env_name']} ({res['provider']}) is LIVE — {res['models_available']} model(s) available"
                    + (f" (e.g. {sample})" if sample else "")
                )
            else:
                self._set_status(f"✗ {name} test failed: {res.get('error', 'unknown error')}", error=True)
        except Exception as exc:
            self._set_status(f"Key test error: {exc}", error=True)

    # ---- Model, Thinking, Role & Budget Handlers ----

    def _on_model_select(self, _event=None) -> None:
        sel = self.models_tree.selection()
        if not sel:
            return
        pid = sel[0]
        self.selected_profile_id = pid
        prof = next((p for p in self.state.get("profiles", []) if p["id"] == pid), None)
        if prof:
            self._highlight_thinking_buttons(prof.get("thinking_level", "off"))

    def _quick_switch_default(self) -> None:
        pid = self.quick_model_var.get().strip()
        if not pid:
            return
        try:
            self.backend.switch_default_model(pid)
            self._set_status(f"Switched company default model → {pid}")
            self.refresh_all()
        except Exception as exc:
            self._set_status(f"Switch failed: {exc}", error=True)

    def _quick_set_thinking(self, level: str) -> None:
        pid = self.selected_profile_id or self.quick_model_var.get().strip()
        if not pid:
            self._set_status("Select a model profile first.", error=True)
            return
        try:
            self.backend.set_thinking_level(pid, level)
            self._set_status(f"Set thinking level for {pid} → {level}")
            self.refresh_all()
        except Exception as exc:
            self._set_status(f"Thinking switch failed: {exc}", error=True)

    def _save_global_budget(self) -> None:
        try:
            val = int(self.global_budget_var.get().strip() or "0")
            self.backend.set_global_token_budget(val)
            lbl = "Unlimited" if val == 0 else format_tokens(val)
            self._set_status(f"Global token budget set to {lbl}")
            self.refresh_all()
        except Exception as exc:
            self._set_status(f"Invalid budget: {exc}", error=True)

    def _set_selected_default(self) -> None:
        pid = self.selected_profile_id or self.quick_model_var.get().strip()
        if not pid:
            return
        try:
            self.backend.switch_default_model(pid)
            self._set_status(f"Company default model → {pid}")
            self.refresh_all()
        except Exception as exc:
            self._set_status(f"Set default failed: {exc}", error=True)

    def _toggle_selected(self) -> None:
        pid = self.selected_profile_id
        if not pid:
            self._set_status("Select a model row first.", error=True)
            return
        prof = next((p for p in self.state.get("profiles", []) if p["id"] == pid), None)
        if not prof:
            return
        target = not bool(prof.get("enabled"))
        try:
            self.backend.toggle_profile(pid, target)
            self._set_status(f"{'Enabled' if target else 'Disabled'} {pid}")
            self.refresh_all()
        except Exception as exc:
            self._set_status(f"Toggle failed: {exc}", error=True)

    def _probe_selected(self) -> None:
        pid = self.selected_profile_id or self.quick_model_var.get().strip()
        if not pid:
            return
        self._set_status(f"Probing {pid} live…", info=True)
        self.root.update_idletasks()
        try:
            res = self.backend.probe_profile(pid, live=True)
            ready = bool(res.get("ready"))
            self._set_status(
                f"Probe {pid}: {'✓ READY' if ready else '✗ NOT READY'} — {res.get('detail', '')}",
                error=not ready,
            )
        except Exception as exc:
            self._set_status(f"Probe failed: {exc}", error=True)

    def _delete_selected(self) -> None:
        pid = self.selected_profile_id
        if not pid:
            return
        try:
            self.backend.delete_profile(pid)
            self.selected_profile_id = None
            self._set_status(f"Deleted profile {pid}")
            self.refresh_all()
        except Exception as exc:
            self._set_status(f"Delete blocked: {exc}", error=True)

    def _seed_defaults(self) -> None:
        try:
            res = self.backend.seed_defaults()
            created = res.get("created", (res.get("result") or {}).get("created", 0))
            self._set_status(f"Seeded {created} starter profile(s).")
            self.refresh_all()
        except Exception as exc:
            self._set_status(f"Seed failed: {exc}", error=True)

    def _parse_picked_role(self) -> tuple[str, str] | None:
        raw = self.role_pick_var.get().strip()
        if not raw or "—" not in raw or ":" not in raw:
            return None
        scope_part = raw.split("—", 1)[0].strip()
        sk, sid = scope_part.split(":", 1)
        return sk.strip(), sid.strip()

    def _assign_selected_to_role(self) -> None:
        pid = self.selected_profile_id or self.quick_model_var.get().strip()
        parsed = self._parse_picked_role()
        if not pid or not parsed:
            self._set_status("Select both a model profile and a role.", error=True)
            return
        try:
            self.backend.assign_role(parsed[0], parsed[1], pid)
            self._set_status(f"Assigned {pid} → {parsed[0]}:{parsed[1]}")
            self.refresh_all()
        except Exception as exc:
            self._set_status(f"Role assign failed: {exc}", error=True)

    def _clear_picked_role(self) -> None:
        parsed = self._parse_picked_role()
        if not parsed:
            return
        try:
            self.backend.clear_role(parsed[0], parsed[1])
            self._set_status(f"Cleared pin on {parsed[0]}:{parsed[1]}")
            self.refresh_all()
        except Exception as exc:
            self._set_status(f"Clear failed: {exc}", error=True)

    # ---- Editor Tab Handlers ----

    def _on_editor_provider_changed(self, _event=None) -> None:
        prov = self.ed_vars["provider"].get().strip()
        known_urls = set(DEFAULT_BASE_URLS.values()) | {""}
        cur_url = self.ed_vars["base_url"].get().strip()
        if cur_url in known_urls:
            self.ed_vars["base_url"].set(DEFAULT_BASE_URLS.get(prov, ""))
        known_refs = set(DEFAULT_CREDENTIAL_ENVS.values()) | {""}
        cur_ref = self.ed_vars["credential_ref"].get().strip()
        if cur_ref in known_refs:
            if prov in LOCAL_KEYLESS_PROVIDERS or prov == "mock":
                self.ed_vars["credential_ref"].set("")
            else:
                self.ed_vars["credential_ref"].set(DEFAULT_CREDENTIAL_ENVS.get(prov, "MODEL_PROVIDER_API_KEY"))

    def _fetch_live_models(self) -> None:
        prov = self.ed_vars["provider"].get().strip()
        base_url = self.ed_vars["base_url"].get().strip() or None
        cred_ref = self.ed_vars["credential_ref"].get().strip() or None
        # If the user already typed an inline API key, save it to the vault before querying!
        inline_key = self.ed_vars["inline_api_key"].get().strip()
        if inline_key and cred_ref:
            try:
                self.backend.save_api_key(cred_ref, inline_key)
                self.ed_vars["inline_api_key"].set("")
            except Exception as exc:
                self._set_status(f"Key save failed: {exc}", error=True)
                return
        self._set_status(f"Fetching live models from {prov}…", info=True)
        self.root.update_idletasks()
        res = self.backend.discover_models(prov, base_url=base_url, credential_ref=cred_ref)
        if res.get("ok") and res.get("models"):
            models = list(res["models"])
            self.ed_model_cb["values"] = models
            if not self.ed_vars["model"].get().strip():
                self.ed_vars["model"].set(models[0])
            self._set_status(f"✓ Loaded {len(models)} live {prov} model(s) into the Model ID dropdown.")
        else:
            self._set_status(f"Model discovery failed: {res.get('error', 'no models returned')}", error=True)

    def _apply_selected_preset(self) -> None:
        raw = self.preset_var.get().strip()
        preset_id = raw.split("—", 1)[0].strip() if "—" in raw else raw
        preset = next((p for p in self.state.get("presets", []) if p["id"] == preset_id), None)
        if not preset:
            return
        self.ed_vars["id"].set(preset["id"])
        self.ed_vars["provider"].set(preset["provider"])
        self.ed_vars["model"].set(preset["model"])
        self.ed_vars["thinking_level"].set(preset.get("thinking_level", "off"))
        self.ed_vars["base_url"].set(preset.get("base_url", ""))
        self.ed_vars["credential_ref"].set(preset.get("credential_ref") or "")
        self.ed_vars["inline_api_key"].set("")
        self.ed_vars["spend_limit_usd"].set("")
        self.ed_vars["token_budget"].set("0")
        self.ed_vars["cents_per_1k_tokens"].set(str(preset.get("cents_per_1k_tokens", 0)))
        self.ed_vars["capabilities"].set(", ".join(preset.get("capabilities", ["text"])))
        allowed = set(preset.get("allowed_data", ["public"]))
        for k, var in self.ed_data.items():
            var.set(k in allowed)
        self.ed_enabled.set(True)
        self._set_status(f"Loaded preset {preset['label']}. Paste an API key below if not yet configured, then click Save.")

    def _edit_selected(self) -> None:
        pid = self.selected_profile_id
        if not pid:
            self._set_status("Select a model row to edit.", info=True)
            return
        prof = next((p for p in self.state.get("profiles", []) if p["id"] == pid), None)
        if not prof:
            return
        b = prof.get("body", {})
        self.ed_vars["id"].set(pid)
        self.ed_vars["provider"].set(b.get("provider", "openai"))
        self.ed_vars["model"].set(b.get("model", ""))
        self.ed_vars["thinking_level"].set(prof.get("thinking_level", "off"))
        self.ed_vars["base_url"].set(b.get("base_url", ""))
        self.ed_vars["credential_ref"].set(b.get("credential_ref") or "")
        self.ed_vars["inline_api_key"].set("")
        lim_usd = prof.get("spend_limit_usd")
        self.ed_vars["spend_limit_usd"].set(f"{lim_usd:.2f}" if lim_usd else "")
        self.ed_vars["token_budget"].set(str(prof.get("token_budget", 0)))
        self.ed_vars["cents_per_1k_tokens"].set(str(b.get("cents_per_1k_tokens", 0)))
        self.ed_vars["max_tokens"].set(str(b.get("max_tokens", 2048)))
        self.ed_vars["capabilities"].set(", ".join(b.get("capabilities", ["text"])))
        allowed = set(b.get("allowed_data", ["public"]))
        for k, var in self.ed_data.items():
            var.set(k in allowed)
        self.ed_enabled.set(bool(prof.get("enabled", True)))
        self.notebook.select(self.tab_editor)

    def _clear_editor(self) -> None:
        self.ed_vars["id"].set("")
        self.ed_vars["model"].set("")
        self.ed_vars["base_url"].set("")
        self.ed_vars["credential_ref"].set("")
        self.ed_vars["inline_api_key"].set("")
        self.ed_vars["spend_limit_usd"].set("")
        self.ed_vars["token_budget"].set("0")
        self.ed_vars["cents_per_1k_tokens"].set("0")
        self.ed_vars["thinking_level"].set("medium")

    def _save_editor_profile(self) -> None:
        try:
            cred_ref = self.ed_vars["credential_ref"].get().strip() or None
            inline_key = self.ed_vars["inline_api_key"].get().strip()
            saved_key_msg = ""
            if inline_key:
                if not cred_ref:
                    prov = self.ed_vars["provider"].get().strip()
                    cred_ref = DEFAULT_CREDENTIAL_ENVS.get(prov, "MODEL_PROVIDER_API_KEY")
                    self.ed_vars["credential_ref"].set(cred_ref)
                kres = self.backend.save_api_key(cred_ref, inline_key)
                self.ed_vars["inline_api_key"].set("")
                saved_key_msg = f" + saved {kres['name']} ({kres['masked']}) to vault"

            caps = [c.strip() for c in self.ed_vars["capabilities"].get().split(",") if c.strip()]
            data_cls = [k for k, v in self.ed_data.items() if v.get()]
            payload = {
                "id": self.ed_vars["id"].get().strip(),
                "provider": self.ed_vars["provider"].get().strip(),
                "model": self.ed_vars["model"].get().strip(),
                "thinking_level": self.ed_vars["thinking_level"].get().strip() or "off",
                "base_url": self.ed_vars["base_url"].get().strip(),
                "credential_ref": cred_ref,
                "spend_limit_usd": self.ed_vars["spend_limit_usd"].get().strip() or 0,
                "token_budget": int(self.ed_vars["token_budget"].get().strip() or "0"),
                "cents_per_1k_tokens": int(self.ed_vars["cents_per_1k_tokens"].get().strip() or "0"),
                "max_tokens": int(self.ed_vars["max_tokens"].get().strip() or "2048"),
                "capabilities": caps or ["text"],
                "allowed_data": data_cls or ["public"],
                "enabled": bool(self.ed_enabled.get()),
            }
            self.backend.save_profile(payload)
            self.selected_profile_id = payload["id"]
            self._set_status(
                f"Saved model profile {payload['id']} (thinking: {payload['thinking_level']}){saved_key_msg}."
            )
            self.refresh_all()
            self.notebook.select(self.tab_models)
        except Exception as exc:
            self._set_status(f"Save failed: {exc}", error=True)

    def _schedule_auto_refresh(self) -> None:
        if self._closing:
            return
        try:
            self._refresh_after_id = self.root.after(15000, self._tick_refresh)
        except self.tk.TclError:
            self._refresh_after_id = None

    def _tick_refresh(self) -> None:
        self._refresh_after_id = None
        if self._closing:
            return
        try:
            self.refresh_all()
        except Exception:
            pass
        if not self._closing:
            self._schedule_auto_refresh()

    def _on_close(self) -> None:
        if self._closing:
            return
        self._closing = True
        for attr in ("_refresh_after_id", "_auto_close_after_id"):
            aid = getattr(self, attr, None)
            if aid is not None:
                setattr(self, attr, None)
                try:
                    self.root.after_cancel(aid)
                except self.tk.TclError:
                    pass
        try:
            self.backend.close()
        except Exception:
            pass
        try:
            self.root.quit()
        except self.tk.TclError:
            pass
        try:
            self.root.destroy()
        except self.tk.TclError:
            pass

    def run(self) -> None:
        try:
            self.root.mainloop()
        finally:
            self._on_close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="fs-corporation-api-manager",
        description="Native desktop API Manager for FS-Corporation (API keys, models, thinking levels, token budget & usage)",
    )
    parser.add_argument("--data-dir", default=None, help="Writable FS-Corporation data directory")
    parser.add_argument("--url", default=None, help="Explicit API URL (e.g. http://127.0.0.1:8000 or https://fs-dev.tail824ab1.ts.net:8448)")
    parser.add_argument("--token", default=None, help="Bearer token (prefer --token-file to keep tokens out of process lists)")
    parser.add_argument("--token-file", default=None, help="Path to 0600 file containing bearer token")
    parser.add_argument("--summary", action="store_true", help="Print JSON summary of models, keys, thinking levels & token usage and exit")
    args = parser.parse_args(argv)

    token_val = args.token
    if not token_val and args.token_file:
        token_val = Path(args.token_file).expanduser().read_text(encoding="utf-8").strip()

    backend = ApiManagerBackend(
        data_dir=Path(args.data_dir) if args.data_dir else None,
        base_url=args.url,
        token=token_val,
    )
    if args.summary:
        try:
            snap = backend.snapshot()
            print(json.dumps({
                "version": __version__,
                "mode": snap["mode"],
                "endpoint": snap["endpoint"],
                "active_default": snap["usage"].get("active_default_profile_id"),
                "global_token_budget": snap["usage"].get("global_token_budget"),
                "total_tokens_used": snap["usage"].get("total_tokens_used"),
                "total_cost_cents": snap["usage"].get("total_cost_cents"),
                "keys_configured": [k["name"] for k in snap.get("api_keys", []) if k.get("configured")],
                "profiles": [
                    {
                        "id": p["id"],
                        "provider": p["body"].get("provider"),
                        "model": p["body"].get("model"),
                        "thinking_level": p.get("thinking_level"),
                        "token_budget": p.get("token_budget"),
                        "enabled": p.get("enabled"),
                    }
                    for p in snap["profiles"]
                ],
            }, indent=2))
            return 0
        finally:
            backend.close()

    try:
        window = ApiManagerWindow(backend)
    except ModuleNotFoundError as exc:
        backend.close()
        if exc.name in ("tkinter", "_tkinter"):
            print(
                "Tkinter GUI support (_tkinter) is not installed in this Python interpreter.\n"
                "Launch via the packaged 'FS-Corporation API Manager' desktop app (which bundles Tcl/Tk),\n"
                "install python-tk for this interpreter, or pass --summary for headless JSON output.",
                file=sys.stderr,
            )
            return 2
        raise
    window.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
