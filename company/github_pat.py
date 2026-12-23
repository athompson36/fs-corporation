"""GitHub Personal Access Token (PAT) integration for private & public repo reading & pulling.

Eliminates the mandatory GitHub App dependency for owners who simply want to:
- Add a GITHUB_TOKEN (classic or fine-grained PAT with Contents: Read) in API Manager
- Browse their private and public GitHub repositories
- Inspect files and project dependencies (package.json, pyproject.toml, requirements.txt, etc.)
- Pull/clone private or public repos safely without writing credentials to .git/config or logs.
"""
from __future__ import annotations

import base64
import os
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Any

import httpx

from .local_drive import parse_dependencies_from_texts
from .local_repos import local_repos_root
from .local_secrets import delete_local_secret, set_local_secret, sync_local_secrets_if_changed

GITHUB_API_BASE = "https://api.github.com"
_REPO_FULL_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_MANIFEST_NAMES = (
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "Cargo.toml",
    "go.mod",
    "platformio.ini",
    "Dockerfile",
    "README.md",
)


def get_github_pat(data_dir: Path | None = None) -> tuple[str | None, str | None]:
    """Return (token, env_var_name) after hot-syncing owner-local secrets.env."""
    sync_local_secrets_if_changed(data_dir)
    for var in ("GITHUB_TOKEN", "GH_TOKEN"):
        val = (os.environ.get(var) or "").strip()
        if val:
            return val, var
    return None, None


def _api_headers(token: str | None) -> dict[str, str]:
    hdrs = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "FS-Corporation",
    }
    if token:
        hdrs["Authorization"] = f"Bearer {token}"
    return hdrs


def _api_get(path: str, token: str | None, *, params: dict[str, Any] | None = None, timeout: float = 12.0) -> tuple[int, Any, dict[str, str]]:
    url = GITHUB_API_BASE + path
    resp = httpx.get(url, headers=_api_headers(token), params=params, timeout=timeout)
    try:
        data = resp.json()
    except Exception:
        data = {"message": resp.text[:300]}
    hdrs = {k.lower(): v for k, v in resp.headers.items()}
    return int(resp.status_code), data, hdrs


def connect_github_pat(company, actor: str, raw_token: str) -> dict[str, Any]:
    """Validate a GitHub Personal Access Token live against /user and save to 0600 local vault."""
    company._ceo_or_admin_companion(actor)
    tok = str(raw_token or "").strip()
    if len(tok) < 12 or "\n" in tok or "\r" in tok or " " in tok:
        raise ValueError("Enter a valid GitHub Personal Access Token (ghp_... or github_pat_...).")
    try:
        code, data, hdrs = _api_get("/user", tok, timeout=10.0)
    except httpx.HTTPError as exc:
        raise ValueError(f"Could not reach GitHub API to verify token: {exc}") from exc
    if code != 200 or not isinstance(data, dict) or not data.get("login"):
        msg = data.get("message") if isinstance(data, dict) else f"HTTP {code}"
        raise PermissionError(f"GitHub rejected token (HTTP {code}): {msg}")

    target_dir = getattr(company, "data_dir", None) or local_repos_root().parent
    set_local_secret(Path(target_dir), "GITHUB_TOKEN", tok)
    scopes = [s.strip() for s in (hdrs.get("x-oauth-scopes") or "").split(",") if s.strip()]
    priv_cnt = int(data.get("total_private_repos") or data.get("owned_private_repos") or 0)
    pub_cnt = int(data.get("public_repos") or 0)
    with company.tx():
        company._event(
            "github_pat.connected",
            {"login": data["login"], "private_repo_count": priv_cnt, "public_repo_count": pub_cnt},
            actor_id=actor,
        )
    return {
        "configured": True,
        "connected": True,
        "env_var": "GITHUB_TOKEN",
        "login": data["login"],
        "name": data.get("name") or data["login"],
        "scopes": scopes,
        "private_repo_count": priv_cnt,
        "public_repo_count": pub_cnt,
        "detail": f"Connected to GitHub as @{data['login']} ({priv_cnt} private, {pub_cnt} public repos).",
    }


def disconnect_github_pat(company, actor: str) -> dict[str, Any]:
    """Remove GITHUB_TOKEN from the owner-local 0600 vault."""
    company._ceo_or_admin_companion(actor)
    target_dir = getattr(company, "data_dir", None) or local_repos_root().parent
    delete_local_secret(Path(target_dir), "GITHUB_TOKEN")
    with company.tx():
        company._event("github_pat.disconnected", {}, actor_id=actor)
    return {"configured": False, "connected": False, "detail": "GitHub Personal Access Token removed."}


def github_pat_status(data_dir: Path | None = None, *, probe_live: bool = True) -> dict[str, Any]:
    """Report whether GITHUB_TOKEN / GH_TOKEN is configured and verify GitHub identity."""
    token, env_var = get_github_pat(data_dir)
    if not token:
        return {
            "configured": False,
            "connected": False,
            "env_var": None,
            "login": None,
            "scopes": [],
            "private_repo_count": 0,
            "public_repo_count": 0,
            "detail": (
                "No GITHUB_TOKEN found in API Manager. Add a GitHub Personal Access Token "
                "(fine-grained with Contents: Read or classic repo scope) in API Manager to access your private repos."
            ),
        }
    if not probe_live:
        return {
            "configured": True,
            "connected": True,
            "env_var": env_var,
            "login": None,
            "scopes": [],
            "detail": f"{env_var} configured in local vault.",
        }

    try:
        code, data, hdrs = _api_get("/user", token, timeout=10.0)
    except httpx.HTTPError as exc:
        return {
            "configured": True,
            "connected": False,
            "env_var": env_var,
            "login": None,
            "scopes": [],
            "detail": f"GitHub API unreachable: {exc}",
        }

    if code != 200 or not isinstance(data, dict) or not data.get("login"):
        msg = data.get("message") if isinstance(data, dict) else f"HTTP {code}"
        return {
            "configured": True,
            "connected": False,
            "env_var": env_var,
            "login": None,
            "scopes": [],
            "detail": f"GitHub token check failed (HTTP {code}): {msg}",
        }

    scopes_raw = hdrs.get("x-oauth-scopes") or ""
    scopes = [s.strip() for s in scopes_raw.split(",") if s.strip()]
    priv_cnt = int(data.get("total_private_repos") or data.get("owned_private_repos") or 0)
    pub_cnt = int(data.get("public_repos") or 0)
    login = str(data["login"])
    return {
        "configured": True,
        "connected": True,
        "env_var": env_var,
        "login": login,
        "name": data.get("name") or login,
        "scopes": scopes,
        "private_repo_count": priv_cnt,
        "public_repo_count": pub_cnt,
        "detail": f"Connected to GitHub as @{login} ({priv_cnt} private, {pub_cnt} public repos accessible).",
    }


def list_pat_repos(
    *,
    query: str = "",
    visibility: str = "all",
    per_page: int = 80,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    """List the owner's private and public GitHub repositories via PAT."""
    token, env_var = get_github_pat(data_dir)
    if not token:
        raise PermissionError(
            "Add GITHUB_TOKEN in API Manager (fine-grained Contents: Read or classic repo scope) to browse private & public GitHub repositories."
        )
    vis = visibility if visibility in ("all", "private", "public") else "all"
    code, data, _ = _api_get(
        "/user/repos",
        token,
        params={
            "visibility": vis,
            "affiliation": "owner,collaborator,organization_member",
            "sort": "updated",
            "per_page": min(100, max(1, int(per_page))),
        },
        timeout=15.0,
    )
    if code != 200 or not isinstance(data, list):
        msg = data.get("message") if isinstance(data, dict) else f"HTTP {code}"
        raise ValueError(f"Could not list GitHub repositories (HTTP {code}): {msg}")

    q = query.strip().lower()
    repos: list[dict[str, Any]] = []
    for r in data:
        if not isinstance(r, dict) or r.get("archived"):
            continue
        full_name = str(r.get("full_name") or "")
        if not _REPO_FULL_RE.match(full_name):
            continue
        desc = str(r.get("description") or "")
        if q and q not in full_name.lower() and q not in desc.lower():
            continue
        repos.append({
            "id": str(r.get("id") or full_name),
            "key": full_name,
            "full_name": full_name,
            "name": str(r.get("name") or full_name.split("/")[-1]),
            "private": bool(r.get("private")),
            "default_branch": str(r.get("default_branch") or "main"),
            "description": desc[:300],
            "language": r.get("language") or "",
            "html_url": r.get("html_url") or f"https://github.com/{full_name}",
            "updated_at": r.get("updated_at") or "",
            "permissions": r.get("permissions") or {},
        })

    return {
        "env_var": env_var,
        "count": len(repos),
        "repositories": repos,
    }


def _validate_owner_repo(owner_repo: str) -> str:
    clean = str(owner_repo or "").strip().strip("/")
    if clean.startswith("https://github.com/"):
        clean = clean[len("https://github.com/"):].strip("/")
    if clean.endswith(".git"):
        clean = clean[:-4]
    if not _REPO_FULL_RE.match(clean):
        raise ValueError("Specify repository as 'owner/repo'")
    owner, name = clean.split("/", 1)
    if owner in (".", "..") or name in (".", ".."):
        raise ValueError("Invalid repository name")
    return clean


def inspect_pat_repo(
    owner_repo: str,
    *,
    ref: str | None = None,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    """Read-only inspection of a private (with GITHUB_TOKEN) or public GitHub repo and its dependencies."""
    full_name = _validate_owner_repo(owner_repo)
    token, _ = get_github_pat(data_dir)

    code, repo_meta, _ = _api_get(f"/repos/{full_name}", token, timeout=12.0)
    if code in (401, 403, 404) and not token:
        raise PermissionError(
            f"GitHub returned HTTP {code} for '{full_name}'. If this is a private repository, "
            "connect a GitHub Personal Access Token (GITHUB_TOKEN with Contents: Read) first."
        )
    if code != 200 or not isinstance(repo_meta, dict):
        msg = repo_meta.get("message") if isinstance(repo_meta, dict) else f"HTTP {code}"
        raise ValueError(f"Unable to read GitHub repo '{full_name}' (HTTP {code}): {msg}")

    branch = (ref or repo_meta.get("default_branch") or "main").strip()
    c_code, root_listing, _ = _api_get(
        f"/repos/{full_name}/contents",
        token,
        params={"ref": branch},
        timeout=12.0,
    )
    top_files: list[str] = []
    present_manifests: list[str] = []
    if c_code == 200 and isinstance(root_listing, list):
        for entry in root_listing:
            if not isinstance(entry, dict):
                continue
            ename = str(entry.get("name") or "")
            etype = str(entry.get("type") or "")
            top_files.append(ename + ("/" if etype == "dir" else ""))
            if etype == "file" and ename in _MANIFEST_NAMES:
                present_manifests.append(ename)

    manifests: dict[str, str] = {}
    for mf in present_manifests[:8]:
        f_code, f_data, _ = _api_get(
            f"/repos/{full_name}/contents/{mf}",
            token,
            params={"ref": branch},
            timeout=10.0,
        )
        if f_code == 200 and isinstance(f_data, dict) and f_data.get("encoding") == "base64":
            try:
                raw = base64.b64decode(f_data.get("content") or "")[:24_000]
                if b"\x00" not in raw:
                    manifests[mf] = raw.decode("utf-8", errors="replace")
            except Exception:
                pass

    deps = parse_dependencies_from_texts(manifests)
    return {
        "source": "github_pat",
        "key": full_name,
        "id": str(repo_meta.get("id") or full_name),
        "full_name": full_name,
        "name": str(repo_meta.get("name") or full_name.split("/")[-1]),
        "private": bool(repo_meta.get("private")),
        "default_branch": branch,
        "description": str(repo_meta.get("description") or "")[:400],
        "language": repo_meta.get("language") or "",
        "html_url": repo_meta.get("html_url") or f"https://github.com/{full_name}",
        "files": sorted(top_files)[:80],
        "manifest_names": sorted(manifests.keys()),
        "dependencies": deps,
        "readme_excerpt": manifests.get("README.md", "")[:1800],
        "untrusted_task_data": True,
    }


def git_auth_env_for_pat(token: str | None) -> dict[str, str]:
    """Build ephemeral Git environment with optional Basic Auth header (never persisted to disk/URL)."""
    env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "DEVELOPER_DIR", "TMPDIR") if k in os.environ}
    env.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_TERMINAL_PROMPT="0",
        GIT_ALLOW_PROTOCOL="https",
        GIT_NO_REPLACE_OBJECTS="1",
    )
    if token:
        b64 = base64.b64encode(f"x-access-token:{token}".encode("utf-8")).decode("ascii")
        env.update(
            GIT_CONFIG_COUNT="1",
            GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
            GIT_CONFIG_VALUE_0="Authorization: Basic " + b64,
        )
    return env


def pull_pat_repo_to_local(
    company,
    actor: str,
    owner_repo: str,
    *,
    branch: str | None = None,
    dest_parent: Path | None = None,
) -> dict[str, Any]:
    """Clone or fast-forward pull a private/public GitHub repo into local repos storage cleanly."""
    company._ceo_or_admin_companion(actor)
    full_name = _validate_owner_repo(owner_repo)
    token, _ = get_github_pat(company.data_dir)

    inspected = inspect_pat_repo(full_name, ref=branch, data_dir=company.data_dir)
    if inspected.get("private") and not token:
        raise PermissionError("Connect GITHUB_TOKEN first to pull private GitHub repositories.")
    target_branch = branch or inspected["default_branch"] or "main"
    root = (dest_parent or local_repos_root()).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    safe_dir_name = re.sub(r"[^A-Za-z0-9._-]+", "-", full_name.split("/")[-1]).strip("-") or "repo"
    target_dir = (root / safe_dir_name).resolve()
    if not target_dir.is_relative_to(root):
        raise ValueError("Invalid target directory")

    remote_url = f"https://github.com/{full_name}.git"
    env = git_auth_env_for_pat(token)

    with tempfile.TemporaryDirectory() as home:
        env["HOME"] = home
        base_flags = [
            "-c", "core.hooksPath=" + home,
            "-c", "core.fsmonitor=false",
            "-c", "protocol.ext.allow=never",
            "-c", "http.followRedirects=false",
        ]
        if (target_dir / ".git").is_dir():
            action = "pulled"
            res = subprocess.run(
                ["git", "-C", str(target_dir), *base_flags, "fetch", "--no-tags", "origin", target_branch],
                capture_output=True, text=True, env=env, timeout=90,
            )
            if res.returncode != 0:
                raise ValueError("Git fetch failed for private repository. Check GITHUB_TOKEN read permissions.")
            res2 = subprocess.run(
                ["git", "-C", str(target_dir), *base_flags, "merge", "--ff-only", "FETCH_HEAD"],
                capture_output=True, text=True, env=env, timeout=60,
            )
            if res2.returncode != 0:
                raise ValueError("Local clone has diverged; cannot fast-forward pull cleanly.")
        else:
            if target_dir.exists():
                raise ValueError(f"Target folder already exists and is not a git repo: {target_dir}")
            action = "cloned"
            res = subprocess.run(
                ["git", *base_flags, "clone", "--branch", target_branch, "--single-branch", remote_url, str(target_dir)],
                capture_output=True, text=True, env=env, timeout=120,
            )
            if res.returncode != 0:
                raise ValueError("Git clone failed. Verify repository name, branch, and GITHUB_TOKEN read access.")

        sha_res = subprocess.run(
            ["git", "-C", str(target_dir), "rev-parse", "HEAD"],
            capture_output=True, text=True, env=env, timeout=10,
        )
        head_sha = (sha_res.stdout or "").strip()

    from .local_drive import register_local_project
    reg = register_local_project(company, actor, str(target_dir))
    return {
        "ok": True,
        "action": action,
        "full_name": full_name,
        "private": inspected["private"],
        "branch": target_branch,
        "head_sha": head_sha,
        "local_path": str(target_dir),
        "dependencies": inspected["dependencies"],
        "registered": reg,
    }
