"""Cross-platform desktop launcher and CLI entry point for packaged FS-Corporation builds.

Designed for macOS (.app / .dmg / .pkg) and Windows (Setup.exe / Portable) installers:
- Stores mutable state (SQLite DB, owner.token, logs) in a per-user writable data dir.
- Binds strictly to loopback (127.0.0.1) unless --allow-remote is explicitly supplied.
- Never prints or embeds the owner token in URLs, arguments, or log files.
- Starts the FastAPI/Uvicorn control service cleanly, opens the CEO Desk in the default
  browser, and shows a compact native control window (falling back cleanly to headless CLI).
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from company import __version__

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def default_data_dir(platform: str | None = None, env: dict[str, str] | None = None) -> Path:
    """Return the platform-standard per-user writable data directory."""
    env_map = os.environ if env is None else env
    override = (env_map.get("FS_CORP_DATA_DIR") or "").strip()
    if override:
        return Path(override).expanduser()
    plat = platform or sys.platform
    if plat == "darwin":
        return Path.home() / "Library" / "Application Support" / "FS-Corporation"
    if plat.startswith("win"):
        local_app = (env_map.get("LOCALAPPDATA") or "").strip()
        if local_app:
            return Path(local_app) / "FS-Corporation"
        return Path.home() / "AppData" / "Local" / "FS-Corporation"
    xdg = (env_map.get("XDG_DATA_HOME") or "").strip()
    if xdg:
        return Path(xdg) / "fs-corporation"
    return Path.home() / ".local" / "share" / "fs-corporation"


def probe_health(host: str, port: int, timeout: float = 0.75) -> dict | None:
    """Return parsed JSON if an FS-Corporation service answers /api/v1/health on host:port."""
    url = f"http://{host}:{port}/api/v1/health"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            body = json.loads(resp.read().decode("utf-8"))
            if isinstance(body, dict) and body.get("ok") is True and "version" in body:
                return body
    except (OSError, ValueError, urllib.error.URLError):
        return None
    return None


def _port_is_free(host: str, port: int) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((host, port))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def select_port(host: str, preferred_port: int, *, strict: bool = False, max_scan: int = 100) -> tuple[int, bool]:
    """Choose a loopback port.

    Returns ``(port, already_running)``. If FS-Corporation is already healthy on
    *preferred_port*, returns ``(preferred_port, True)``. Otherwise finds the
    first free port starting at *preferred_port*.
    """
    if probe_health(host, preferred_port) is not None:
        return preferred_port, True
    if _port_is_free(host, preferred_port):
        return preferred_port, False
    if strict:
        raise RuntimeError(f"Port {preferred_port} on {host} is already in use.")
    for candidate in range(preferred_port + 1, preferred_port + max_scan):
        if probe_health(host, candidate) is not None:
            return candidate, True
        if _port_is_free(host, candidate):
            return candidate, False
    raise RuntimeError(
        f"Could not find an available loopback port in range {preferred_port}..{preferred_port + max_scan - 1}."
    )


def open_folder(path: Path) -> None:
    """Open *path* in Finder (macOS), Explorer (Windows), or xdg-open (Linux)."""
    target = str(path.resolve())
    if sys.platform == "darwin":
        subprocess.Popen(["open", target])
    elif sys.platform.startswith("win"):
        os.startfile(target)  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["xdg-open", target])


class ManagedServer:
    """Run FastAPI/Uvicorn cleanly inside a background thread with graceful shutdown."""

    def __init__(self, *, host: str, port: int, data_dir: Path, log_file: Path | None = None):
        self.host = host
        self.port = port
        self.data_dir = data_dir
        self.db_path = data_dir / "company.db"
        self.token_path = data_dir / "owner.token"
        self.log_file = log_file
        self._server = None
        self._app = None
        self._company = None
        self._thread: threading.Thread | None = None
        self._error: BaseException | None = None
        self._ready = threading.Event()
        self._stop_lock = threading.Lock()
        self._company_closed = False

    def _close_company_once(self) -> None:
        with self._stop_lock:
            if self._company_closed or self._company is None:
                return
            self._company_closed = True
            comp = self._company
            self._company = None
        try:
            comp.close()
        except Exception:
            pass

    def start(self, timeout: float = 20.0) -> dict:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        os.environ["FS_CORP_DATA_DIR"] = str(self.data_dir)
        from company.local_secrets import load_local_secrets_into_env
        load_local_secrets_into_env(self.data_dir)
        if not os.environ.get("FS_CORP_LOCAL_REPOS_DIR") and not os.environ.get("FS_CORP_INSTALL_DIR"):
            sources = self.data_dir / "local repos"
            sources.mkdir(mode=0o700, exist_ok=True)
            os.environ["FS_CORP_LOCAL_REPOS_DIR"] = str(sources)
        # Ensure we are NOT blocked by a missing relative cwd when running from Finder / Start Menu
        from company.core import Company
        from company.service import bootstrap_owner, create_app
        import uvicorn

        company = Company(str(self.db_path))
        self._company = company
        self._company_closed = False
        try:
            bootstrap_owner(company, self.token_path)
            company.bootstrap_starter_workspace("human-ceo")
            app = create_app(company, desktop_mode=(self.host in LOOPBACK_HOSTS))
            self._app = app
        except BaseException:
            self._close_company_once()
            raise

        log_config = uvicorn.config.LOGGING_CONFIG.copy()
        if self.log_file is not None:
            self.log_file.parent.mkdir(parents=True, exist_ok=True)
            log_config = None  # Disable TTY log formatting when running under pythonw/macOS .app

        config = uvicorn.Config(
            app,
            host=self.host,
            port=self.port,
            log_level="warning" if self.log_file is not None else "info",
            log_config=log_config,
            timeout_graceful_shutdown=2,
        )
        server = uvicorn.Server(config)
        # Prevent uvicorn from trying to install signal handlers from a non-main thread.
        server.install_signal_handlers = lambda: None  # type: ignore[assignment]
        self._server = server

        def _run() -> None:
            try:
                server.run()
            except BaseException as exc:  # pragma: no cover - surfaced to caller
                self._error = exc
            finally:
                self._close_company_once()
                self._ready.set()

        self._thread = threading.Thread(target=_run, name="fs-corp-uvicorn", daemon=True)
        self._thread.start()

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self._error is not None:
                self.stop(timeout=2.0)
                raise RuntimeError(f"Control service failed to start: {self._error}") from self._error
            health = probe_health(self.host, self.port, timeout=0.5)
            if health is not None:
                return health
            time.sleep(0.15)
        self.stop(timeout=2.0)
        raise RuntimeError(f"Control service did not become healthy on http://{self.host}:{self.port} within {timeout}s.")

    def stop(self, timeout: float = 5.0) -> None:
        app = self._app
        if app is not None:
            sig = getattr(app.state, "signal_shutdown", None)
            if callable(sig):
                try:
                    sig()
                except Exception:
                    pass
            flag = getattr(app.state, "shutdown_flag", None)
            if flag is not None:
                try:
                    flag.set()
                except Exception:
                    pass
        server = self._server
        if server is not None:
            server.should_exit = True
        thread = self._thread
        if thread is not None and thread.is_alive():
            grace = min(timeout, 2.5)
            thread.join(timeout=grace)
            if thread.is_alive() and server is not None:
                server.force_exit = True
                remaining = max(0.5, timeout - grace)
                thread.join(timeout=remaining)
        if thread is None or not thread.is_alive():
            self._close_company_once()


def _run_tk_window(
    *,
    base_url: str,
    data_dir: Path,
    token_path: Path,
    managed: ManagedServer | None,
    reused: bool,
) -> bool:
    """Display the native desktop control window. Returns False if tkinter is unavailable."""
    try:
        import tkinter as tk
        from tkinter import ttk
    except Exception:
        return False

    try:
        root = tk.Tk()
    except Exception:
        return False

    root.title(f"FS-Corporation {__version__}")
    root.geometry("500x375")
    root.minsize(460, 345)
    bg = "#0b1120"
    card_bg = "#131d33"
    fg = "#f8fafc"
    muted = "#94a3b8"
    aurora = "#34d399"
    root.configure(bg=bg)

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass
    ui_font = "Helvetica Neue" if sys.platform == "darwin" else ("Segoe UI" if sys.platform.startswith("win") else "Helvetica")
    style.configure(".", background=bg, foreground=fg, bordercolor="#243452", lightcolor="#243452", darkcolor="#243452", focuscolor=bg)
    style.configure("LauncherPrimary.TButton", background="#2563eb", foreground="#ffffff", bordercolor="#3b82f6", lightcolor="#2563eb", darkcolor="#1d4ed8", focuscolor="#2563eb", font=(ui_font, 10, "bold"), borderwidth=1, relief="flat", padding=(12, 8))
    style.map("LauncherPrimary.TButton", background=[("active", "#3b82f6"), ("pressed", "#1d4ed8")], foreground=[("disabled", "#94a3b8")])
    style.configure("LauncherSecondary.TButton", background="#1e293b", foreground="#f1f5f9", font=(ui_font, 10), bordercolor="#334155", lightcolor="#1e293b", darkcolor="#1e293b", focuscolor="#1e293b", borderwidth=1, relief="flat", padding=(10, 7))
    style.map("LauncherSecondary.TButton", background=[("active", "#334155"), ("pressed", "#475569")], foreground=[("disabled", "#64748b")])
    style.configure("LauncherAccent.TButton", background="#059669", foreground="#ffffff", bordercolor="#10b981", lightcolor="#059669", darkcolor="#047857", focuscolor="#059669", font=(ui_font, 10, "bold"), borderwidth=1, relief="flat", padding=(10, 7))
    style.map("LauncherAccent.TButton", background=[("active", "#10b981"), ("pressed", "#047857")])
    style.configure("LauncherDanger.TButton", background="#991b1b", foreground="#fee2e2", bordercolor="#b91c1c", lightcolor="#991b1b", darkcolor="#7f1d1d", focuscolor="#991b1b", font=(ui_font, 10, "bold"), borderwidth=1, relief="flat", padding=(10, 7))
    style.map("LauncherDanger.TButton", background=[("active", "#b91c1c"), ("pressed", "#7f1d1d")])

    frame = tk.Frame(root, bg=bg, padx=20, pady=18)
    frame.pack(fill="both", expand=True)

    tk.Label(
        frame,
        text="FS-CORPORATION",
        font=(ui_font, 15, "bold"),
        fg=fg,
        bg=bg,
        anchor="w",
    ).pack(fill="x")
    tk.Label(
        frame,
        text=f"Version {__version__} · Local Loopback Control Plane",
        font=(ui_font, 10),
        fg=muted,
        bg=bg,
        anchor="w",
    ).pack(fill="x", pady=(2, 12))

    card = tk.Frame(frame, bg=card_bg, padx=14, pady=12, highlightbackground="#243452", highlightthickness=1)
    card.pack(fill="x", pady=(0, 12))

    status_text = (
        f"Connected to existing server at {base_url}"
        if reused
        else f"Running on {base_url} (loopback only)"
    )
    tk.Label(card, text=status_text, font=(ui_font, 11, "bold"), fg=aurora, bg=card_bg, anchor="w").pack(fill="x")
    tk.Label(card, text=f"Data folder: {data_dir}", font=(ui_font, 9), fg=muted, bg=card_bg, anchor="w", wraplength=410, justify="left").pack(fill="x", pady=(6, 2))
    tk.Label(card, text=f"Owner token file: {token_path}", font=(ui_font, 9), fg=muted, bg=card_bg, anchor="w", wraplength=410, justify="left").pack(fill="x")

    notice_var = tk.StringVar(
        value="Local Desktop mode active — CEO Desk opens automatically with full owner access (no sign-in needed)."
    )
    tk.Label(frame, textvariable=notice_var, font=(ui_font, 9), fg=muted, bg=bg, anchor="w", wraplength=450, justify="left").pack(fill="x", pady=(0, 8))

    ota_var = tk.StringVar(value=f"Updates: checking latest release (installed v{__version__})…")
    ota_row = tk.Frame(frame, bg=bg)
    ota_row.pack(fill="x", pady=(0, 10))
    ota_label = tk.Label(ota_row, textvariable=ota_var, font=(ui_font, 9, "bold"), fg=muted, bg=bg, anchor="w")
    ota_label.pack(side="left", fill="x", expand=True)
    ota_btn = ttk.Button(
        ota_row,
        text="Check Updates",
        command=lambda: webbrowser.open(f"{base_url}/desk#ota-updates-panel"),
        style="LauncherSecondary.TButton",
        cursor="hand2",
    )
    ota_btn.pack(side="right", padx=(8, 0))

    closing = {"flag": False}
    ota_queue: queue.SimpleQueue[tuple[str, str | None]] = queue.SimpleQueue()
    ota_poll_after_id: dict[str, str | None] = {"id": None}

    def _bg_check_ota() -> None:
        try:
            from company import ota
            res = ota.check_for_updates(None, data_dir=data_dir, desktop_mode=True, timeout=6.0)
            if res.get("update_available") and res.get("latest_version"):
                ota_queue.put(("update", str(res["latest_version"])))
            else:
                ota_queue.put(("uptodate", None))
        except Exception:
            ota_queue.put(("offline", None))

    def _poll_ota_queue() -> None:
        ota_poll_after_id["id"] = None
        if closing["flag"]:
            return
        try:
            kind, ver = ota_queue.get_nowait()
        except queue.Empty:
            if not closing["flag"]:
                try:
                    ota_poll_after_id["id"] = root.after(150, _poll_ota_queue)
                except tk.TclError:
                    pass
            return
        try:
            if kind == "update" and ver:
                ota_var.set(f"Update available: v{ver} (installed v{__version__})")
                ota_label.configure(fg=aurora)
                ota_btn.configure(text=f"Install v{ver}", style="LauncherAccent.TButton")
            elif kind == "uptodate":
                ota_var.set(f"Up to date (v{__version__})")
            else:
                ota_var.set(f"Installed v{__version__} · offline (click to check updates)")
        except tk.TclError:
            pass

    ota_poll_after_id["id"] = root.after(150, _poll_ota_queue)
    threading.Thread(target=_bg_check_ota, name="fs-corp-ota-check", daemon=True).start()

    def copy_token() -> None:
        if closing["flag"]:
            return
        try:
            tok = token_path.read_text(encoding="utf-8").strip()
            if not tok:
                notice_var.set("Owner token file is empty.")
                return
            root.clipboard_clear()
            root.clipboard_append(tok)
            root.update()
            notice_var.set("Owner token copied to clipboard (never stored in browser URL).")
        except (OSError, tk.TclError) as exc:
            try:
                notice_var.set(f"Could not read owner token: {exc}")
            except tk.TclError:
                pass

    def quit_app() -> None:
        if closing["flag"]:
            return
        closing["flag"] = True
        aid = ota_poll_after_id.get("id")
        if aid is not None:
            ota_poll_after_id["id"] = None
            try:
                root.after_cancel(aid)
            except tk.TclError:
                pass
        try:
            root.withdraw()
            root.update_idletasks()
        except tk.TclError:
            pass
        if managed is not None:
            managed.stop(timeout=4.0)
        try:
            root.quit()
        except tk.TclError:
            pass
        try:
            root.destroy()
        except tk.TclError:
            pass

    btn_row1 = tk.Frame(frame, bg=bg)
    btn_row1.pack(fill="x", pady=(0, 8))
    ttk.Button(
        btn_row1,
        text="Open CEO Desk",
        command=lambda: webbrowser.open(f"{base_url}/desk"),
        style="LauncherPrimary.TButton",
        cursor="hand2",
    ).pack(side="left", expand=True, fill="x", padx=(0, 8))
    ttk.Button(
        btn_row1,
        text="Copy Owner Token",
        command=copy_token,
        style="LauncherSecondary.TButton",
        cursor="hand2",
    ).pack(side="left", expand=True, fill="x")

    btn_row2 = tk.Frame(frame, bg=bg)
    btn_row2.pack(fill="x")

    def open_api_manager() -> None:
        env = os.environ.copy()
        env["FS_CORP_DATA_DIR"] = str(data_dir)
        subprocess.Popen(
            [
                sys.executable,
                "-m",
                "company.api_manager_app",
                "--data-dir",
                str(data_dir),
                "--url",
                base_url,
            ],
            env=env,
        )

    ttk.Button(
        btn_row2,
        text="API Manager",
        command=open_api_manager,
        style="LauncherAccent.TButton",
        cursor="hand2",
    ).pack(side="left", expand=True, fill="x", padx=(0, 6))
    ttk.Button(
        btn_row2,
        text="Open Welcome",
        command=lambda: webbrowser.open(f"{base_url}/welcome"),
        style="LauncherSecondary.TButton",
        cursor="hand2",
    ).pack(side="left", expand=True, fill="x", padx=(0, 6))
    ttk.Button(
        btn_row2,
        text="Data Folder",
        command=lambda: open_folder(data_dir),
        style="LauncherSecondary.TButton",
        cursor="hand2",
    ).pack(side="left", expand=True, fill="x", padx=(0, 6))
    ttk.Button(
        btn_row2,
        text="Quit" if reused else "Stop & Quit",
        command=quit_app,
        style="LauncherDanger.TButton",
        cursor="hand2",
    ).pack(side="left", expand=True, fill="x")

    root.protocol("WM_DELETE_WINDOW", quit_app)
    if sys.platform == "darwin":
        try:
            root.createcommand("tk::mac::Quit", quit_app)
        except Exception:
            pass
    try:
        root.mainloop()
    finally:
        quit_app()
    return True


def _run_cli_subcommand(subcmd: str, rest: list[str], data_dir: Path) -> int:
    data_dir.mkdir(parents=True, exist_ok=True)
    db_path = str(data_dir / "company.db")
    if subcmd == "version":
        print(f"fs-corporation {__version__}")
        return 0
    if subcmd == "doctor":
        info = {
            "version": __version__,
            "python": sys.version.split()[0],
            "executable": sys.executable,
            "platform": sys.platform,
            "data_dir": str(data_dir),
            "db_path": db_path,
            "token_file": str(data_dir / "owner.token"),
            "app_root": str(Path(__file__).resolve().parents[1]),
        }
        print(json.dumps(info, indent=2))
        return 0
    if subcmd == "update":
        from company import ota
        from company.core import Company

        up = argparse.ArgumentParser(prog="fs-corporation update")
        up.add_argument("action", nargs="?", default="check", choices=["status", "check", "download", "apply"])
        up.add_argument("--data-dir", default=None)
        up.add_argument("--manifest-url", default=None)
        up.add_argument("--channel", default=None)
        up.add_argument("--artifact", default=None)
        up.add_argument("--dry-run", action="store_true")
        uargs = up.parse_args(rest)
        ddir = Path(uargs.data_dir).expanduser() if uargs.data_dir else data_dir
        ddir.mkdir(parents=True, exist_ok=True)
        comp = Company(str(ddir / "company.db"))
        try:
            if uargs.action == "status":
                out = ota.get_ota_status(comp, data_dir=ddir, desktop_mode=True)
            elif uargs.action == "check":
                out = ota.check_for_updates(
                    comp,
                    data_dir=ddir,
                    desktop_mode=True,
                    manifest_url=uargs.manifest_url,
                    channel=uargs.channel,
                    actor="human-ceo",
                )
            elif uargs.action == "download":
                out = ota.download_update(
                    comp,
                    data_dir=ddir,
                    desktop_mode=True,
                    artifact_id=uargs.artifact,
                    manifest_url=uargs.manifest_url,
                    channel=uargs.channel,
                    actor="human-ceo",
                )
            else:
                out = ota.apply_update(
                    comp,
                    data_dir=ddir,
                    desktop_mode=True,
                    artifact_id=uargs.artifact,
                    dry_run=uargs.dry_run,
                    actor="human-ceo",
                )
            print(json.dumps(out, indent=2))
            return 0
        except (ota.OtaError, ota.OtaAuthRequiredError, ota.OtaIntegrityError, ota.OtaNotAllowedError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2), file=sys.stderr)
            return 1
        finally:
            comp.close()
    if subcmd == "api-manager":
        from company.api_manager_app import main as api_manager_main

        argv = list(rest)
        if "--data-dir" not in argv:
            argv = ["--data-dir", str(data_dir), *argv]
        return api_manager_main(argv)
    if subcmd == "serve":
        from company.service import main as service_main

        argv = ["company.service"]
        if "--data-dir" not in rest:
            argv.extend(["--data-dir", str(data_dir)])
        argv.extend(rest)
        old_argv = sys.argv
        try:
            sys.argv = argv
            service_main()
        finally:
            sys.argv = old_argv
        return 0
    if subcmd in {"demo", "status", "backup", "restore", "consultant"}:
        from company.__main__ import main as cli_main

        argv = ["company", subcmd]
        if "--db" not in rest:
            argv.extend(["--db", db_path])
        argv.extend(rest)
        old_argv = sys.argv
        try:
            sys.argv = argv
            cli_main()
        finally:
            sys.argv = old_argv
        return 0
    raise SystemExit(f"Unknown subcommand: {subcmd}")


def main(argv: list[str] | None = None) -> int:
    args_list = list(sys.argv[1:] if argv is None else argv)
    if args_list and args_list[0] in {"serve", "demo", "status", "backup", "restore", "consultant", "doctor", "version", "api-manager", "update"}:
        return _run_cli_subcommand(args_list[0], args_list[1:], default_data_dir())

    parser = argparse.ArgumentParser(
        prog="fs-corporation",
        description="FS-Corporation desktop launcher and loopback control plane",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Preferred loopback port (default 8000)")
    parser.add_argument("--strict-port", action="store_true", help="Fail instead of scanning if port is busy")
    parser.add_argument("--data-dir", default=None, help="Writable directory for SQLite DB and owner.token")
    parser.add_argument("--no-browser", action="store_true", help="Do not automatically open the browser")
    parser.add_argument("--no-gui", action="store_true", help="Run in headless terminal mode without Tk window")
    parser.add_argument("--allow-remote", action="store_true", help="Allow binding beyond loopback")
    parser.add_argument("--version", action="store_true", help="Print version and exit")
    args = parser.parse_args(args_list)

    if args.version:
        print(f"fs-corporation {__version__}")
        return 0

    if args.host not in LOOPBACK_HOSTS and not args.allow_remote:
        raise SystemExit(
            "Refusing to bind a non-loopback address without --allow-remote. "
            "Keep 127.0.0.1 for local desktop access."
        )

    data_dir = Path(args.data_dir).expanduser() if args.data_dir else default_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    token_path = data_dir / "owner.token"
    log_file = data_dir / "server.log" if not args.no_gui else None

    port, already_running = select_port(args.host, args.port, strict=args.strict_port)
    base_url = f"http://{args.host}:{port}"
    managed: ManagedServer | None = None

    if not already_running:
        managed = ManagedServer(host=args.host, port=port, data_dir=data_dir, log_file=log_file)
        managed.start()

    if not args.no_browser:
        webbrowser.open(f"{base_url}/desk")

    if not args.no_gui:
        if _run_tk_window(
            base_url=base_url,
            data_dir=data_dir,
            token_path=token_path,
            managed=managed,
            reused=already_running,
        ):
            return 0

    # Headless / CLI foreground mode
    print(f"FS-Corporation {__version__} ready at {base_url}/desk", flush=True)
    print(f"  Data directory: {data_dir}", flush=True)
    print(f"  Owner token file: {token_path}", flush=True)
    if already_running:
        print("  Reusing already running FS-Corporation instance.", flush=True)
        return 0

    stop_event = threading.Event()

    def _handle_sig(_signum, _frame):
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _handle_sig)
        except (ValueError, OSError):
            pass

    try:
        while not stop_event.is_set():
            stop_event.wait(0.5)
    finally:
        if managed is not None:
            managed.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
