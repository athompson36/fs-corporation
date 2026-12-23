"""Owner-authorized local drive browser & project folder inspector for native desktop mode.

Security boundary:
- Browsing arbitrary local drive folders is permitted ONLY in native local desktop mode
  (desktop_mode=True) or when explicitly enabled by the operator via
  FS_CORP_ALLOW_LOCAL_DRIVE_BROWSE=1. Hosted/remote servers fail closed.
- Sensitive OS/credential directories (.ssh, .gnupg, .aws, /etc, Keychains, etc.) are denied.
- Selecting a folder explicitly records owner authorization in the event log; presence of
  unrelated folders on disk never grants worker access.
- All file contents read from user projects are untrusted task data, never policy authority.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

from .local_repos import local_repos_root

_FORBIDDEN_DIR_NAMES = frozenset({
    ".ssh",
    ".gnupg",
    ".aws",
    ".azure",
    ".kube",
    ".docker",
    "keychains",
})

_FORBIDDEN_PREFIXES = (
    "/etc",
    "/private/etc",
    "/private/var/db",
    "/private/var/root",
    "/system",
    "/sbin",
    "/usr/sbin",
    "/var/db",
    "/var/root",
    "/proc",
    "/sys",
    "/dev",
)

_MANIFEST_FILES = (
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "Cargo.toml",
    "go.mod",
    "platformio.ini",
    "Makefile",
    "Dockerfile",
    "README.md",
)

_SKIP_TREE_DIRS = frozenset({
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    "target",
    ".next",
    ".nuxt",
    ".cache",
})


def is_local_drive_browse_allowed(*, desktop_mode: bool = False) -> bool:
    if desktop_mode:
        return True
    return (os.environ.get("FS_CORP_ALLOW_LOCAL_DRIVE_BROWSE") or "").strip() == "1"


def _is_forbidden_path(path: Path) -> bool:
    try:
        resolved = path.resolve()
    except OSError:
        return True
    lower = str(resolved).lower()
    for pref in _FORBIDDEN_PREFIXES:
        if lower == pref or lower.startswith(pref + "/"):
            return True
    for part in resolved.parts:
        if part.lower() in _FORBIDDEN_DIR_NAMES:
            return True
    return False


def _sanitize_git_remote(raw: str | None) -> str | None:
    if not raw:
        return None
    url = raw.strip()
    # Strip any embedded credentials (https://user:pass@host/...)
    url = re.sub(r"^(https?://)[^/@\s]+@", r"\1", url)
    return url if re.fullmatch(r"(?:https://|git@)[\w.-]+[:/][\w./-]+", url) else None


def _detect_git_info(path: Path) -> tuple[bool, str | None, str | None]:
    git_dir = path / ".git"
    if not git_dir.exists() or git_dir.is_symlink():
        return False, None, None
    remote = None
    branch = None
    try:
        out = subprocess.run(
            ["git", "-C", str(path), "remote", "get-url", "origin"],
            check=False,
            capture_output=True,
            text=True,
            timeout=3,
        )
        if out.returncode == 0:
            remote = _sanitize_git_remote(out.stdout)
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        out_b = subprocess.run(
            ["git", "-C", str(path), "symbolic-ref", "--short", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
            timeout=3,
        )
        if out_b.returncode == 0 and out_b.stdout.strip():
            branch = out_b.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return True, remote, branch


def _detect_stack(path: Path) -> list[str]:
    tags: list[str] = []
    if (path / "pyproject.toml").is_file() or (path / "requirements.txt").is_file():
        tags.append("Python")
    if (path / "package.json").is_file():
        tags.append("Node/JS")
    if (path / "Cargo.toml").is_file():
        tags.append("Rust")
    if (path / "go.mod").is_file():
        tags.append("Go")
    if (path / "platformio.ini").is_file():
        tags.append("ESP32/Embedded")
    if (path / "Dockerfile").is_file() or (path / "docker-compose.yml").is_file():
        tags.append("Docker")
    return tags


def parse_dependencies_from_texts(manifests: dict[str, str]) -> list[dict[str, str]]:
    """Parse dependency lists deterministically from standard project manifest files."""
    deps: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()

    def _add(ecosystem: str, name: str, spec: str = "", kind: str = "runtime") -> None:
        clean_name = name.strip()
        if not clean_name or (ecosystem, clean_name) in seen:
            return
        seen.add((ecosystem, clean_name))
        deps.append({
            "ecosystem": ecosystem,
            "name": clean_name[:120],
            "spec": spec.strip()[:80],
            "kind": kind,
        })

    if "package.json" in manifests:
        try:
            pkg = json.loads(manifests["package.json"])
            for k, v in (pkg.get("dependencies") or {}).items():
                _add("npm", str(k), str(v), "runtime")
            for k, v in (pkg.get("devDependencies") or {}).items():
                _add("npm", str(k), str(v), "dev")
        except Exception:
            pass

    if "requirements.txt" in manifests:
        for line in manifests["requirements.txt"].splitlines():
            clean = line.split("#", 1)[0].strip()
            if not clean or clean.startswith(("-", "git+", "http://", "https://")):
                continue
            m = re.match(r"^([A-Za-z0-9_.\-]+(?:\[[A-Za-z0-9_,.\-]+\])?)\s*(.*)$", clean)
            if m:
                _add("python", m.group(1), m.group(2), "runtime")

    if "pyproject.toml" in manifests:
        text = manifests["pyproject.toml"]
        in_deps = False
        for line in text.splitlines():
            stripped = line.strip()
            if re.match(r"^dependencies\s*=\s*\[", stripped):
                in_deps = True
                inline = stripped.split("[", 1)[1]
                for item in re.findall(r'["\']([^"\']+)["\']', inline):
                    m = re.match(r"^([A-Za-z0-9_.\-]+(?:\[[A-Za-z0-9_,.\-]+\])?)\s*(.*)$", item.strip())
                    if m:
                        _add("python", m.group(1), m.group(2), "runtime")
                if "]" in inline:
                    in_deps = False
                continue
            if in_deps:
                for item in re.findall(r'["\']([^"\']+)["\']', stripped):
                    m = re.match(r"^([A-Za-z0-9_.\-]+(?:\[[A-Za-z0-9_,.\-]+\])?)\s*(.*)$", item.strip())
                    if m:
                        _add("python", m.group(1), m.group(2), "runtime")
                if "]" in stripped:
                    in_deps = False

    if "go.mod" in manifests:
        for line in manifests["go.mod"].splitlines():
            m = re.match(r"^\s*([a-z0-9.\-]+/[A-Za-z0-9_.\-/]+)\s+(v[0-9][^\s]*)", line)
            if m:
                _add("go", m.group(1), m.group(2), "runtime")

    if "Cargo.toml" in manifests:
        in_sec = False
        for line in manifests["Cargo.toml"].splitlines():
            s = line.strip()
            if s.startswith("["):
                in_sec = s in ("[dependencies]", "[dev-dependencies]")
                continue
            if in_sec and "=" in s and not s.startswith("#"):
                k, _, v = s.partition("=")
                _add("cargo", k.strip(), v.strip().strip('"')[:60], "runtime")

    return deps[:120]


def quick_roots() -> list[dict[str, str]]:
    """Return helpful local drive bookmark roots for the owner's computer."""
    roots: list[dict[str, str]] = []
    seen: set[str] = set()

    def _add(label: str, path: Path) -> None:
        try:
            r = path.expanduser().resolve()
        except OSError:
            return
        if not r.is_dir() or _is_forbidden_path(r):
            return
        key = str(r)
        if key in seen:
            return
        seen.add(key)
        roots.append({"label": label, "path": key})

    home = Path.home()
    _add("Home", home)
    for sub in ("Documents", "Desktop", "Projects", "Developer", "Code", "src", "repos"):
        _add(sub, home / sub)
    _add("FS-Corp Local Repos", local_repos_root())

    if sys.platform == "darwin":
        vols = Path("/Volumes")
        if vols.is_dir():
            for child in sorted(vols.iterdir(), key=lambda p: p.name.lower()):
                nm = child.name
                if (
                    child.is_dir()
                    and not nm.startswith(".")
                    and not nm.startswith("com.apple.TimeMachine")
                    and not nm.endswith(" - Data")
                ):
                    _add(f"Drive: {nm}", child)
    elif sys.platform.startswith("win"):
        for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            drive = Path(f"{letter}:\\")
            if drive.is_dir():
                _add(f"Drive {letter}:\\", drive)

    return roots


def browse_directory(raw_path: str | None = None, *, show_hidden: bool = False) -> dict[str, Any]:
    """Browse directories on the owner's local drive (read-only listing)."""
    if raw_path and str(raw_path).strip():
        target = Path(str(raw_path).strip()).expanduser()
    else:
        docs = Path.home() / "Documents"
        target = docs if docs.is_dir() else Path.home()

    try:
        resolved = target.resolve()
    except OSError as exc:
        raise ValueError(f"Cannot resolve directory: {exc}") from exc

    if not resolved.exists() or not resolved.is_dir():
        raise ValueError(f"Directory does not exist: {resolved}")
    if _is_forbidden_path(resolved):
        raise PermissionError("System or credential directory cannot be browsed.")

    entries: list[dict[str, Any]] = []
    try:
        children = sorted(resolved.iterdir(), key=lambda p: p.name.lower())
    except PermissionError as exc:
        raise PermissionError(f"Permission denied reading {resolved}") from exc

    for child in children:
        if len(entries) >= 250:
            break
        if child.is_symlink():
            continue
        if not show_hidden and child.name.startswith("."):
            continue
        try:
            is_dir = child.is_dir()
        except OSError:
            continue
        if not is_dir or _is_forbidden_path(child):
            continue
        is_git, remote, branch = _detect_git_info(child)
        stack = _detect_stack(child)
        entries.append({
            "name": child.name,
            "path": str(child),
            "is_git_repo": is_git,
            "git_branch": branch,
            "git_remote": remote,
            "has_readme": (child / "README.md").is_file() or (child / "readme.md").is_file(),
            "stack": stack,
        })

    cur_is_git, cur_remote, cur_branch = _detect_git_info(resolved)
    parent = str(resolved.parent) if resolved.parent != resolved and not _is_forbidden_path(resolved.parent) else None

    return {
        "path": str(resolved),
        "name": resolved.name or str(resolved),
        "parent": parent,
        "is_git_repo": cur_is_git,
        "git_branch": cur_branch,
        "git_remote": cur_remote,
        "stack": _detect_stack(resolved),
        "quick_roots": quick_roots(),
        "directories": entries,
    }


def inspect_local_folder(raw_path: str) -> dict[str, Any]:
    """Read-only inspection of a local project folder's files, manifests, and dependencies."""
    if not raw_path or not str(raw_path).strip():
        raise ValueError("Folder path is required")
    resolved = Path(str(raw_path).strip()).expanduser().resolve()
    if not resolved.is_dir():
        raise ValueError(f"Local folder not found: {resolved}")
    if _is_forbidden_path(resolved):
        raise PermissionError("System or credential directory cannot be inspected.")

    is_git, remote, branch = _detect_git_info(resolved)
    stack = _detect_stack(resolved)
    manifests: dict[str, str] = {}
    for mf in _MANIFEST_FILES:
        fp = resolved / mf
        if fp.is_file() and not fp.is_symlink():
            try:
                raw = fp.read_bytes()[:24_000]
                if b"\x00" not in raw:
                    manifests[mf] = raw.decode("utf-8", errors="replace")
            except OSError:
                pass

    top_files: list[str] = []
    try:
        for child in sorted(resolved.iterdir(), key=lambda p: p.name.lower()):
            if child.name.startswith(".") or child.name in _SKIP_TREE_DIRS or child.is_symlink():
                continue
            top_files.append(child.name + ("/" if child.is_dir() else ""))
            if len(top_files) >= 60:
                break
    except OSError:
        pass

    deps = parse_dependencies_from_texts(manifests)
    readme = manifests.get("README.md", "")[:1800]

    return {
        "source": "local_path",
        "key": str(resolved),
        "name": resolved.name or str(resolved),
        "path": str(resolved),
        "is_git_repo": is_git,
        "git_branch": branch,
        "git_remote": remote,
        "stack": stack,
        "files": top_files,
        "manifest_names": sorted(manifests.keys()),
        "dependencies": deps,
        "readme_excerpt": readme,
        "untrusted_task_data": True,
    }


def native_pick_folder(initial_dir: str | None = None) -> dict[str, Any]:
    """Open an OS-native folder selection dialog on macOS / Windows / Linux desktop."""
    start = Path(initial_dir).expanduser().resolve() if initial_dir else Path.home()
    if not start.is_dir():
        start = Path.home()

    selected: str | None = None
    if sys.platform == "darwin":
        script = (
            f'POSIX path of (choose folder with prompt "Select a project folder for FS-Corporation" '
            f'default location POSIX file "{str(start).replace(chr(34), chr(92) + chr(34))}")'
        )
        try:
            res = subprocess.run(
                ["osascript", "-e", script],
                check=False,
                capture_output=True,
                text=True,
                timeout=120,
            )
            if res.returncode == 0 and res.stdout.strip():
                selected = res.stdout.strip().rstrip("/") or "/"
        except (OSError, subprocess.TimeoutExpired):
            selected = None
    else:
        try:
            import tkinter as tk
            from tkinter import filedialog

            root = tk.Tk()
            root.withdraw()
            try:
                root.attributes("-topmost", True)
            except Exception:
                pass
            chosen = filedialog.askdirectory(
                initialdir=str(start),
                title="Select a project folder for FS-Corporation",
            )
            root.destroy()
            if chosen:
                selected = str(Path(chosen).resolve())
        except Exception:
            selected = None

    if not selected:
        return {"selected": False, "path": None}
    info = inspect_local_folder(selected)
    return {"selected": True, **info}


def register_local_project(company, actor: str, raw_path: str) -> dict[str, Any]:
    """Persist explicit owner authorization for a local project folder."""
    company._ceo_or_admin_companion(actor)
    info = inspect_local_folder(raw_path)
    with company.tx():
        company._event(
            "local_project.registered",
            {
                "path": info["path"],
                "name": info["name"],
                "is_git_repo": info["is_git_repo"],
                "git_branch": info["git_branch"],
                "git_remote": info["git_remote"],
                "stack": info["stack"],
                "dependency_count": len(info["dependencies"]),
            },
            actor_id=actor,
        )
    return info


def list_registered_local_projects(company) -> list[dict[str, Any]]:
    """Return owner-registered local project folders (newest first, deduplicated by path)."""
    rows = company.db.execute(
        "SELECT at, body FROM events WHERE kind='local_project.registered' ORDER BY seq DESC LIMIT 100"
    ).fetchall()
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for row in rows:
        try:
            body = json.loads(row["body"] or "{}")
        except Exception:
            continue
        p = str(body.get("path") or "").strip()
        if not p or p in seen:
            continue
        path_obj = Path(p)
        if not path_obj.is_dir() or _is_forbidden_path(path_obj):
            continue
        seen.add(p)
        out.append({
            "key": p,
            "path": p,
            "name": body.get("name") or path_obj.name,
            "is_git_repo": (path_obj / ".git").exists(),
            "git_branch": body.get("git_branch"),
            "git_remote": body.get("git_remote"),
            "stack": body.get("stack") or _detect_stack(path_obj),
            "dependency_count": int(body.get("dependency_count") or 0),
            "registered_at": row["at"],
        })
    return out


def get_registered_local_project(company, raw_path: str) -> Path | None:
    """Return resolved Path ONLY if explicitly registered by the owner (fail-closed)."""
    if not raw_path:
        return None
    try:
        target = str(Path(raw_path).expanduser().resolve())
    except OSError:
        return None
    for item in list_registered_local_projects(company):
        if item["path"] == target:
            p = Path(target)
            if p.is_dir() and not _is_forbidden_path(p):
                return p
    return None


def save_uploaded_local_folder(
    company,
    actor: str,
    folder_name: str,
    files: list[dict[str, Any]],
) -> dict[str, Any]:
    """Save a browser-picked local project folder snapshot safely under <data_dir>/uploaded-projects/.

    Works on both hosted web deployments (e.g. fs-tech.io Live Demo) and native desktop without
    ever exposing the server host filesystem. All uploaded content is treated strictly as untrusted
    task data; secret-like filenames and unsafe relative paths are rejected.
    """
    from .repo_gateway import allowed as safe_rel_path

    company._ceo_or_admin_companion(actor)
    clean_name = re.sub(r"[^A-Za-z0-9._-]+", "-", str(folder_name or "").strip()).strip("-.")[:64]
    if not clean_name:
        clean_name = "local-project"
    if not isinstance(files, list) or not files:
        raise ValueError("Select a folder containing at least one readable text/manifest file.")
    if len(files) > 150:
        files = files[:150]

    base_root = (
        (Path(company.data_dir) / "uploaded-projects")
        if getattr(company, "data_dir", None)
        else Path(local_repos_root().parent / "uploaded-projects")
    ).resolve()
    base_root.mkdir(parents=True, exist_ok=True)
    target_dir = (base_root / clean_name).resolve()
    if not target_dir.is_relative_to(base_root) or target_dir == base_root:
        raise ValueError("Invalid folder name.")
    target_dir.mkdir(parents=True, exist_ok=True)

    written = 0
    skipped = 0
    total_bytes = 0
    max_total_bytes = 3 * 1024 * 1024  # 3 MB cap per folder upload
    max_file_bytes = 48_000

    for entry in files:
        if not isinstance(entry, dict):
            skipped += 1
            continue
        rel = str(entry.get("path") or "").replace("\\", "/").lstrip("/")
        # Strip leading root folder name if browser webkitRelativePath prefixed it
        if "/" in rel:
            first_seg, rest = rel.split("/", 1)
            if first_seg.lower() == clean_name.lower() or first_seg == str(folder_name or "").strip():
                rel = rest
        if not rel or not safe_rel_path(rel):
            skipped += 1
            continue
        content = entry.get("content")
        if not isinstance(content, str) or "\x00" in content:
            skipped += 1
            continue
        raw = content.encode("utf-8", errors="replace")
        if len(raw) > max_file_bytes or total_bytes + len(raw) > max_total_bytes:
            skipped += 1
            continue
        dest = (target_dir / rel).resolve()
        if not dest.is_relative_to(target_dir):
            skipped += 1
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        total_bytes += len(raw)
        written += 1

    if written == 0:
        seed = f"# {clean_name}\n\nLocal project folder uploaded via browser.\n"
        (target_dir / "PROJECT_NOTES.md").write_text(seed, encoding="utf-8")
        written = 1

    info = register_local_project(company, actor, str(target_dir))
    info["uploaded_via_browser"] = True
    info["files_saved"] = written
    info["files_skipped"] = skipped
    return info
