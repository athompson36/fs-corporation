"""Over-The-Air (OTA) update engine for FS-Corporation (ADR-091).

Architecture and fail-closed security boundaries:
- Update checks fetch the signed-checksum JSON manifest (default:
  ``https://fs-tech.io/api/v1/updates/fs-corporation/latest.json``).
- Remote manifest/download URLs must use HTTPS; plain HTTP is accepted strictly
  for loopback hosts (``127.0.0.1``, ``localhost``, ``::1``) in local tests.
- Every download URL and auth endpoint MUST share the manifest's exact origin
  (scheme + host + port); off-origin redirects are rejected fail-closed so
  FS-Tech Bearer tokens are never sent to untrusted hosts.
- Every downloaded package is streamed to a temporary ``.part`` file while
  computing SHA-256 and verifying BOTH exact 64-hex SHA-256 match (against the
  manifest and optional ``X-Checksum-SHA256`` header) and exact byte length.
  Mismatched files are deleted immediately.
- Downloading and applying updates is permitted strictly in native desktop mode
  (``desktop_mode=True``) or when explicitly enabled via
  ``FS_CORP_ALLOW_OTA_INSTALL=1``. Hosted container deployments remain
  read-only (check-only) and fail closed (``403``) on download/apply.
- Before applying any verified update, a timestamped SQLite backup of
  ``company.db`` is created via ``Company.backup()`` and the staged file's
  SHA-256 is re-verified on disk (TOCTOU defense).
- FS-Tech Vault authentication tokens (obtained via browser device-code pairing
  or explicit login) are persisted strictly in ``<data_dir>/ota/ota-auth.json``
  with mode ``0600`` and are NEVER returned to the browser, SQLite, or logs.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform as py_platform
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlencode, urljoin, urlsplit, urlunsplit

import httpx

from company import __version__

DEFAULT_MANIFEST_URL = "https://fs-tech.io/api/v1/updates/fs-corporation/latest.json"
DEFAULT_CHANNEL = "beta"
VALID_CHANNELS = ("beta", "stable")
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
MAX_DOWNLOAD_BYTES = 512 * 1024 * 1024  # 512 MiB hard stream cap
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_SEMVER_RE = re.compile(
    r"^\s*v?(?P<core>\d+(?:\.\d+)*)(?:-(?P<pre>[0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?\s*$"
)


class OtaError(ValueError):
    """Invalid OTA manifest, configuration, or request."""


class OtaAuthRequiredError(PermissionError):
    """Authenticated FS-Tech Vault session is required to download this artifact."""


class OtaIntegrityError(RuntimeError):
    """Downloaded or staged update artifact failed SHA-256 or byte-size verification."""


class OtaNotAllowedError(PermissionError):
    """OTA download/install is disabled in hosted container deployments."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _origin_of(url: str) -> tuple[str, str, int]:
    parsed = urlsplit(url)
    scheme = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").lower()
    port = parsed.port or (443 if scheme == "https" else 80)
    return (scheme, host, port)


def _origin_base(url: str) -> str:
    parsed = urlsplit(url)
    return f"{parsed.scheme.lower()}://{parsed.netloc}"


def validate_ota_url(url: str) -> str:
    """Validate an OTA manifest/endpoint URL.

    Allows HTTPS for remote hosts and HTTP strictly for loopback hosts.
    Rejects embedded credentials, fragments, and non-HTTP(S) schemes.
    """
    cleaned = str(url or "").strip()
    if not cleaned:
        raise OtaError("OTA manifest URL is required.")
    try:
        parsed = urlsplit(cleaned)
        host = (parsed.hostname or "").lower()
        _ = parsed.port
    except ValueError as exc:
        raise OtaError("Invalid OTA URL.") from exc
    scheme = (parsed.scheme or "").lower()
    if not host or parsed.username is not None or parsed.password is not None or parsed.fragment:
        raise OtaError("OTA URL must specify a host with no embedded credentials or fragment.")
    if scheme == "https":
        return cleaned
    if scheme == "http" and host in LOOPBACK_HOSTS:
        return cleaned
    raise OtaError("OTA URL must use https:// (plain http:// is allowed only for loopback testing).")


def validate_same_origin(target_url: str, manifest_url: str, *, label: str = "download URL") -> str:
    """Ensure *target_url* is valid and shares the exact origin of *manifest_url*."""
    clean_target = validate_ota_url(target_url)
    clean_manifest = validate_ota_url(manifest_url)
    if _origin_of(clean_target) != _origin_of(clean_manifest):
        raise OtaError(
            f"Refusing {label} from untrusted origin (must match manifest origin {_origin_base(clean_manifest)})."
        )
    return clean_target


def parse_version(version_str: str) -> tuple[tuple[int, ...], tuple[tuple[int, int | str], ...]]:
    """Parse a semantic version into a deterministic sortable tuple."""
    match = _SEMVER_RE.match(str(version_str or ""))
    if not match:
        raise OtaError(f"Invalid version string: {version_str!r}")
    core = tuple(int(p) for p in match.group("core").split("."))
    pre_raw = match.group("pre")
    if not pre_raw:
        return core, ()
    pre_parts: list[tuple[int, int | str]] = []
    for tok in pre_raw.split("."):
        if tok.isdigit():
            pre_parts.append((0, int(tok)))
        else:
            pre_parts.append((1, tok.lower()))
    return core, tuple(pre_parts)


def compare_versions(a: str, b: str) -> int:
    """Return -1 if a < b, 0 if a == b, 1 if a > b (SemVer 2.0 ordering)."""
    core_a, pre_a = parse_version(a)
    core_b, pre_b = parse_version(b)
    max_len = max(len(core_a), len(core_b))
    pad_a = core_a + (0,) * (max_len - len(core_a))
    pad_b = core_b + (0,) * (max_len - len(core_b))
    if pad_a != pad_b:
        return -1 if pad_a < pad_b else 1
    if not pre_a and not pre_b:
        return 0
    if not pre_a:
        return 1  # Release > pre-release
    if not pre_b:
        return -1
    if pre_a != pre_b:
        return -1 if pre_a < pre_b else 1
    return 0


def is_newer_version(latest: str, current: str) -> bool:
    """Return True iff *latest* is strictly newer than *current*."""
    return compare_versions(latest, current) > 0


def _safe_filename(name: str) -> str:
    raw = str(name or "").strip()
    if not raw or "/" in raw or "\\" in raw or "\x00" in raw or raw in {".", ".."}:
        raise OtaError(f"Unsafe OTA artifact filename: {name!r}")
    if Path(raw).name != raw:
        raise OtaError(f"Unsafe OTA artifact filename: {name!r}")
    return raw


def _validate_sha256(digest: str) -> str:
    clean = str(digest or "").strip().lower()
    if not _SHA256_RE.match(clean):
        raise OtaError(f"Manifest artifact is missing a valid 64-hex SHA-256 checksum: {digest!r}")
    return clean


def detect_host_platform(
    *, sys_platform: str | None = None, machine: str | None = None
) -> dict[str, Any]:
    plat = (sys_platform or sys.platform).lower()
    mach = (machine or py_platform.machine() or "").lower()
    if plat == "darwin":
        arch = "arm64" if mach in {"arm64", "aarch64"} else "x64"
        return {
            "os": "macos",
            "arch": arch,
            "label": f"macOS ({arch})",
            "preferred_ids": ["corp-macos-pkg", "corp-macos-dmg"],
        }
    if plat.startswith("win") or plat == "cygwin":
        return {
            "os": "windows",
            "arch": "x64",
            "label": "Windows (x64)",
            "preferred_ids": ["corp-windows-setup", "corp-windows-portable"],
        }
    return {
        "os": "linux",
        "arch": mach or "x64",
        "label": f"Linux ({mach or 'x64'})",
        "preferred_ids": ["corp-control-plane", "corp-docker-deploy"],
    }


def can_install_ota(desktop_mode: bool) -> bool:
    """Return True only for native desktop builds or explicit owner override."""
    if desktop_mode:
        return True
    return os.environ.get("FS_CORP_ALLOW_OTA_INSTALL", "").strip().lower() in {"1", "true", "yes"}


def _ota_dir(data_dir: Path) -> Path:
    d = Path(data_dir) / "ota"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _state_path(data_dir: Path) -> Path:
    return _ota_dir(data_dir) / "state.json"


def _auth_path(data_dir: Path) -> Path:
    return _ota_dir(data_dir) / "ota-auth.json"


def _downloads_dir(data_dir: Path) -> Path:
    d = _ota_dir(data_dir) / "downloads"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _backups_dir(data_dir: Path) -> Path:
    d = _ota_dir(data_dir) / "backups"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _load_state(data_dir: Path) -> dict[str, Any]:
    p = _state_path(data_dir)
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_state(data_dir: Path, state: dict[str, Any]) -> None:
    p = _state_path(data_dir)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(tmp, p)


def _read_auth_raw(data_dir: Path) -> dict[str, Any] | None:
    p = _auth_path(data_dir)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not str(data.get("token") or "").strip():
        return None
    expires_at = str(data.get("expires_at") or "").strip()
    if expires_at:
        try:
            exp_dt = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=timezone.utc)
            if exp_dt <= datetime.now(timezone.utc):
                return None
        except ValueError:
            pass
    return data


def _write_auth_raw(
    data_dir: Path,
    *,
    token: str,
    origin: str,
    user: dict[str, Any] | None = None,
    expires_at: str | None = None,
) -> dict[str, Any]:
    tok = str(token or "").strip()
    if not tok:
        raise OtaError("Auth server did not return a session token.")
    safe_user = {}
    if isinstance(user, dict):
        for k in ("id", "email", "username", "name", "role", "betaStatus"):
            if user.get(k) is not None:
                safe_user[k] = user.get(k)
    payload = {
        "token": tok,
        "origin": origin,
        "user": safe_user,
        "expires_at": str(expires_at or ""),
        "connected_at": _now_iso(),
    }
    p = _auth_path(data_dir)
    tmp = p.with_suffix(".json.tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, sort_keys=True)
    finally:
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
    os.replace(tmp, p)
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass
    return ota_auth_status(data_dir)


def ota_auth_status(data_dir: Path) -> dict[str, Any]:
    """Return safe FS-Tech Vault OTA auth status (never returns raw token)."""
    rec = _read_auth_raw(data_dir)
    if not rec:
        return {
            "authenticated": False,
            "user": None,
            "origin": None,
            "expires_at": None,
            "connected_at": None,
        }
    return {
        "authenticated": True,
        "user": rec.get("user") or {},
        "origin": rec.get("origin"),
        "expires_at": rec.get("expires_at") or None,
        "connected_at": rec.get("connected_at") or None,
    }


def disconnect_ota_account(data_dir: Path) -> dict[str, Any]:
    """Remove stored FS-Tech Vault OTA session token."""
    p = _auth_path(data_dir)
    if p.exists():
        p.unlink()
    return ota_auth_status(data_dir)


def resolve_ota_config(
    company: Any | None = None,
    *,
    manifest_url: str | None = None,
    channel: str | None = None,
) -> dict[str, Any]:
    enabled = True
    auto_check = True
    eff_channel = DEFAULT_CHANNEL
    eff_url = DEFAULT_MANIFEST_URL
    if company is not None and hasattr(company, "effective_setting"):
        try:
            enabled = bool(company.effective_setting("FS_CORP_OTA_ENABLED"))
            auto_check = bool(company.effective_setting("FS_CORP_OTA_AUTO_CHECK"))
            eff_channel = str(company.effective_setting("FS_CORP_OTA_CHANNEL") or DEFAULT_CHANNEL)
            eff_url = str(company.effective_setting("FS_CORP_OTA_MANIFEST_URL") or DEFAULT_MANIFEST_URL)
        except Exception:
            pass
    else:
        eff_url = os.environ.get("FS_CORP_OTA_MANIFEST_URL") or DEFAULT_MANIFEST_URL
        eff_channel = os.environ.get("FS_CORP_OTA_CHANNEL") or DEFAULT_CHANNEL
        enabled = os.environ.get("FS_CORP_OTA_ENABLED", "true").strip().lower() not in {"0", "false", "no"}
        auto_check = os.environ.get("FS_CORP_OTA_AUTO_CHECK", "true").strip().lower() not in {"0", "false", "no"}
    if manifest_url:
        eff_url = manifest_url
    if channel:
        eff_channel = channel
    eff_channel = str(eff_channel).strip().lower() or DEFAULT_CHANNEL
    if eff_channel not in VALID_CHANNELS:
        raise OtaError(f"Unsupported OTA channel {eff_channel!r}; expected one of {VALID_CHANNELS}.")
    eff_url = validate_ota_url(eff_url)
    return {
        "enabled": enabled,
        "auto_check": auto_check,
        "channel": eff_channel,
        "manifest_url": eff_url,
    }


def list_manifest_artifacts(manifest: dict[str, Any], manifest_url: str) -> list[dict[str, Any]]:
    platforms = manifest.get("platforms")
    if not isinstance(platforms, dict) or not platforms:
        raise OtaError("OTA manifest does not list any downloadable platforms.")
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for pkey, entry in platforms.items():
        if not isinstance(entry, dict):
            continue
        art_id = str(entry.get("id") or entry.get("artifactId") or pkey).strip()
        if not art_id or art_id in seen:
            continue
        seen.add(art_id)
        file_name = _safe_filename(str(entry.get("fileName") or entry.get("filename") or ""))
        sha256 = _validate_sha256(str(entry.get("sha256") or ""))
        dl_url = validate_same_origin(
            str(entry.get("url") or ""), manifest_url, label=f"artifact {art_id} URL"
        )
        size_bytes = int(entry.get("sizeBytes") or 0)
        items.append({
            "platform_key": str(pkey),
            "id": art_id,
            "file_name": file_name,
            "url": dl_url,
            "sha256": sha256,
            "size_bytes": size_bytes,
            "size_label": str(entry.get("sizeLabel") or ""),
            "platform": str(entry.get("platform") or ""),
            "arch": str(entry.get("arch") or ""),
            "requires_auth": bool(entry.get("requiresAuth", manifest.get("requiresAuth", True))),
        })
    if not items:
        raise OtaError("OTA manifest contained zero valid artifacts.")
    return items


def select_artifact(
    artifacts: list[dict[str, Any]],
    *,
    artifact_id: str | None = None,
    sys_platform: str | None = None,
    machine: str | None = None,
) -> dict[str, Any]:
    if artifact_id:
        wanted = str(artifact_id).strip()
        for a in artifacts:
            if wanted in {a["id"], a["platform_key"], a["file_name"]}:
                return a
        raise OtaError(f"Artifact {wanted!r} is not present in the latest OTA manifest.")
    host = detect_host_platform(sys_platform=sys_platform, machine=machine)
    by_id = {a["id"]: a for a in artifacts}
    for pref in host["preferred_ids"]:
        if pref in by_id:
            return by_id[pref]
    want_os = host["os"]
    for a in artifacts:
        pl = (a.get("platform") or "").lower()
        if want_os == "macos" and "mac" in pl:
            return a
        if want_os == "windows" and "win" in pl:
            return a
    return artifacts[0]


def _resolve_auth_endpoints(data_dir: Path, manifest_url: str) -> dict[str, str]:
    base = _origin_base(manifest_url)
    defaults = {
        "deviceStart": f"{base}/api/v1/auth/device/start",
        "devicePoll": f"{base}/api/v1/auth/device/poll",
        "login": f"{base}/api/v1/auth/login",
        "me": f"{base}/api/v1/auth/me",
    }
    state = _load_state(data_dir)
    raw_eps = state.get("auth_endpoints")
    if isinstance(raw_eps, dict):
        for k in defaults:
            candidate = str(raw_eps.get(k) or "").strip()
            if candidate:
                try:
                    defaults[k] = validate_same_origin(candidate, manifest_url, label=f"auth endpoint {k}")
                except OtaError:
                    pass
    return defaults


def _append_event(company: Any | None, actor: str | None, event_type: str, payload: dict[str, Any]) -> None:
    if company is None or not hasattr(company, "_event"):
        return
    try:
        with company.tx():
            company._event(event_type, payload, actor_id=actor or "human-ceo")
    except Exception:
        pass


def _create_pre_update_backup(company: Any, dest: Path) -> str:
    """Create a consistent SQLite backup safely even when inside an active tx()."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    db_path = getattr(company, "db_path", None)
    in_tx = getattr(company, "_tx_depth", 0) > 0
    if in_tx and db_path and str(db_path) != ":memory:" and Path(db_path).is_file():
        src = sqlite3.connect(f"file:{Path(db_path).resolve()}?mode=ro", uri=True, timeout=5.0)
        dst = sqlite3.connect(str(dest))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        return str(dest)
    return str(company.backup(dest))


def _build_manifest_request_url(manifest_url: str, channel: str) -> str:
    parsed = urlsplit(manifest_url)
    if parsed.query:
        return manifest_url
    q = urlencode({"channel": channel})
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, q, ""))


def check_for_updates(
    company: Any | None,
    *,
    data_dir: Path | None = None,
    desktop_mode: bool = False,
    manifest_url: str | None = None,
    channel: str | None = None,
    current_version: str | None = None,
    actor: str | None = None,
    sys_platform: str | None = None,
    machine: str | None = None,
    timeout: float = 15.0,
) -> dict[str, Any]:
    """Fetch and validate the latest OTA manifest and compare against current version."""
    cfg = resolve_ota_config(company, manifest_url=manifest_url, channel=channel)
    cur_ver = str(current_version or __version__).strip()
    ddir = Path(data_dir) if data_dir is not None else Path(company.data_dir)
    req_url = _build_manifest_request_url(cfg["manifest_url"], cfg["channel"])

    try:
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            resp = client.get(
                req_url,
                headers={
                    "Accept": "application/json",
                    "Cache-Control": "no-cache",
                    "User-Agent": f"FS-Corporation/{cur_ver}",
                },
            )
    except httpx.HTTPError as exc:
        raise OtaError(f"Could not reach OTA update server ({cfg['manifest_url']}): {exc}") from exc

    if resp.status_code != 200:
        detail = ""
        try:
            body = resp.json()
            detail = str(body.get("error") or body.get("detail") or "")
        except ValueError:
            detail = resp.text[:200]
        raise OtaError(f"OTA manifest server returned HTTP {resp.status_code}{': ' + detail if detail else ''}.")

    try:
        manifest = resp.json()
    except ValueError as exc:
        raise OtaError("OTA manifest response was not valid JSON.") from exc
    if not isinstance(manifest, dict):
        raise OtaError("OTA manifest response must be a JSON object.")

    latest_version = str(manifest.get("version") or "").strip()
    if not latest_version:
        raise OtaError("OTA manifest is missing a 'version' field.")
    # Validate SemVer strictly
    update_available = is_newer_version(latest_version, cur_ver)
    artifacts = list_manifest_artifacts(manifest, cfg["manifest_url"])
    recommended = select_artifact(artifacts, sys_platform=sys_platform, machine=machine)

    auth_eps = {}
    if isinstance(manifest.get("authEndpoints"), dict):
        for k, v in manifest["authEndpoints"].items():
            try:
                auth_eps[str(k)] = validate_same_origin(str(v), cfg["manifest_url"], label=f"auth endpoint {k}")
            except OtaError:
                pass

    state = _load_state(ddir)
    checked_at = _now_iso()
    state.update({
        "last_checked_at": checked_at,
        "manifest_url": cfg["manifest_url"],
        "channel": str(manifest.get("channel") or cfg["channel"]),
        "latest_version": latest_version,
        "pub_date": str(manifest.get("pubDate") or ""),
        "release_notes": str(manifest.get("releaseNotes") or ""),
        "release_url": str(manifest.get("releaseUrl") or ""),
        "requires_auth": bool(manifest.get("requiresAuth", True)),
        "available": bool(manifest.get("available", True)),
        "artifacts": artifacts,
        "auth_endpoints": auth_eps,
        "last_error": None,
    })
    _save_state(ddir, state)

    _append_event(company, actor, "ota.checked", {
        "current_version": cur_ver,
        "latest_version": latest_version,
        "channel": state["channel"],
        "update_available": update_available,
        "recommended_artifact": recommended["id"],
    })

    return get_ota_status(
        company,
        data_dir=ddir,
        desktop_mode=desktop_mode,
        current_version=cur_ver,
        sys_platform=sys_platform,
        machine=machine,
    )


def get_ota_status(
    company: Any | None,
    *,
    data_dir: Path | None = None,
    desktop_mode: bool = False,
    current_version: str | None = None,
    sys_platform: str | None = None,
    machine: str | None = None,
) -> dict[str, Any]:
    """Return cached OTA update status without making outbound network calls."""
    cfg = resolve_ota_config(company)
    cur_ver = str(current_version or __version__).strip()
    ddir = Path(data_dir) if data_dir is not None else Path(company.data_dir)
    state = _load_state(ddir)
    host = detect_host_platform(sys_platform=sys_platform, machine=machine)

    latest_version = state.get("latest_version")
    update_available = False
    if latest_version:
        try:
            update_available = is_newer_version(str(latest_version), cur_ver)
        except OtaError:
            update_available = False

    artifacts = state.get("artifacts") if isinstance(state.get("artifacts"), list) else []
    recommended = None
    if artifacts:
        try:
            recommended = select_artifact(artifacts, sys_platform=sys_platform, machine=machine)
        except OtaError:
            recommended = artifacts[0]

    downloaded = state.get("downloaded") if isinstance(state.get("downloaded"), dict) else None
    if downloaded:
        dl_path = Path(str(downloaded.get("path") or ""))
        if not dl_path.is_file():
            downloaded = None

    install_allowed = can_install_ota(desktop_mode)
    return {
        "current_version": cur_ver,
        "latest_version": latest_version,
        "update_available": update_available,
        "up_to_date": bool(latest_version) and not update_available,
        "enabled": cfg["enabled"],
        "auto_check": cfg["auto_check"],
        "channel": state.get("channel") or cfg["channel"],
        "manifest_url": cfg["manifest_url"],
        "pub_date": state.get("pub_date") or None,
        "release_notes": state.get("release_notes") or "",
        "release_url": state.get("release_url") or "",
        "requires_auth": bool(state.get("requires_auth", True)),
        "last_checked_at": state.get("last_checked_at") or None,
        "desktop_mode": bool(desktop_mode),
        "install_allowed": install_allowed,
        "host_platform": host,
        "recommended_artifact": recommended,
        "artifacts": artifacts,
        "auth": ota_auth_status(ddir),
        "downloaded": downloaded,
        "last_backup_path": state.get("last_backup_path") or None,
        "last_applied_at": state.get("last_applied_at") or None,
        "last_applied_version": state.get("last_applied_version") or None,
        "last_error": state.get("last_error") or None,
    }


def start_device_auth(
    company: Any | None,
    *,
    data_dir: Path | None = None,
    desktop_mode: bool = False,
    manifest_url: str | None = None,
    timeout: float = 15.0,
) -> dict[str, Any]:
    """Start an FS-Tech Vault browser device-code pairing flow for OTA downloads."""
    if not can_install_ota(desktop_mode):
        raise OtaNotAllowedError(
            "OTA Vault authentication is only available on Native Desktop installations (hosted servers update via Docker)."
        )
    cfg = resolve_ota_config(company, manifest_url=manifest_url)
    ddir = Path(data_dir) if data_dir is not None else Path(company.data_dir)
    eps = _resolve_auth_endpoints(ddir, cfg["manifest_url"])
    host = detect_host_platform()
    hostname = socket.gethostname() or "desktop"
    fp = hashlib.sha256(f"fscorp-ota:{hostname}:{host['os']}:{ddir}".encode("utf-8")).hexdigest()[:32]

    try:
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            resp = client.post(
                eps["deviceStart"],
                json={
                    "machineFingerprint": fp,
                    "machineName": f"FS-Corporation ({hostname})",
                    "osPlatform": host["label"],
                },
                headers={"Accept": "application/json", "User-Agent": f"FS-Corporation/{__version__}"},
            )
    except httpx.HTTPError as exc:
        raise OtaError(f"Could not contact FS-Tech device pairing endpoint: {exc}") from exc

    if resp.status_code not in {200, 201}:
        raise OtaError(f"FS-Tech device pairing start failed (HTTP {resp.status_code}).")
    data = resp.json()
    device_code = str(data.get("deviceCode") or "").strip()
    user_code = str(data.get("userCode") or "").strip()
    ver_path = str(data.get("verificationPath") or f"/account?deviceCode={user_code}").strip()
    if not device_code or not user_code:
        raise OtaError("FS-Tech device pairing response was missing deviceCode/userCode.")
    verification_url = urljoin(_origin_base(cfg["manifest_url"]) + "/", ver_path.lstrip("/"))
    validate_same_origin(verification_url, cfg["manifest_url"], label="verification URL")
    return {
        "device_code": device_code,
        "user_code": user_code,
        "verification_url": verification_url,
        "expires_in_seconds": int(data.get("expiresInSeconds") or 900),
        "poll_interval_seconds": int(data.get("pollIntervalSeconds") or 2),
    }


def poll_device_auth(
    company: Any | None,
    device_code: str,
    *,
    data_dir: Path | None = None,
    desktop_mode: bool = False,
    manifest_url: str | None = None,
    timeout: float = 15.0,
) -> dict[str, Any]:
    """Poll FS-Tech device pairing status and persist verified token to 0600 ota-auth.json."""
    if not can_install_ota(desktop_mode):
        raise OtaNotAllowedError("OTA Vault authentication is disabled in hosted mode.")
    code = str(device_code or "").strip()
    if not code:
        raise OtaError("device_code is required.")
    cfg = resolve_ota_config(company, manifest_url=manifest_url)
    ddir = Path(data_dir) if data_dir is not None else Path(company.data_dir)
    eps = _resolve_auth_endpoints(ddir, cfg["manifest_url"])

    try:
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            resp = client.post(
                eps["devicePoll"],
                json={"deviceCode": code},
                headers={"Accept": "application/json", "User-Agent": f"FS-Corporation/{__version__}"},
            )
    except httpx.HTTPError as exc:
        raise OtaError(f"Could not contact FS-Tech device poll endpoint: {exc}") from exc

    if resp.status_code == 202:
        return {"status": "authorization_pending", "authenticated": False}
    if resp.status_code == 410:
        return {"status": "expired", "authenticated": False}
    if resp.status_code in {403, 404}:
        return {"status": "invalid", "authenticated": False}
    if resp.status_code != 200:
        raise OtaError(f"Unexpected response from FS-Tech device poll (HTTP {resp.status_code}).")

    data = resp.json()
    if data.get("status") != "approved" or not data.get("token"):
        return {"status": str(data.get("status") or "authorization_pending"), "authenticated": False}
    auth_info = _write_auth_raw(
        ddir,
        token=str(data["token"]),
        origin=_origin_base(cfg["manifest_url"]),
        user=data.get("user") if isinstance(data.get("user"), dict) else None,
        expires_at=str(data.get("expiresAt") or ""),
    )
    return {"status": "approved", **auth_info}


def login_ota_account(
    company: Any | None,
    identifier: str,
    password: str,
    *,
    data_dir: Path | None = None,
    desktop_mode: bool = False,
    manifest_url: str | None = None,
    timeout: float = 15.0,
) -> dict[str, Any]:
    """Authenticate directly against FS-Tech Vault for OTA binary downloads."""
    if not can_install_ota(desktop_mode):
        raise OtaNotAllowedError("OTA Vault authentication is disabled in hosted mode.")
    ident = str(identifier or "").strip()
    pw = str(password or "")
    if not ident or not pw:
        raise OtaError("Email/username and password are required.")
    cfg = resolve_ota_config(company, manifest_url=manifest_url)
    ddir = Path(data_dir) if data_dir is not None else Path(company.data_dir)
    eps = _resolve_auth_endpoints(ddir, cfg["manifest_url"])

    try:
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            resp = client.post(
                eps["login"],
                json={"identifier": ident, "email": ident, "password": pw},
                headers={"Accept": "application/json", "User-Agent": f"FS-Corporation/{__version__}"},
            )
    except httpx.HTTPError as exc:
        raise OtaError(f"Could not contact FS-Tech login endpoint: {exc}") from exc

    if resp.status_code in {401, 403}:
        detail = "Invalid FS-Tech credentials."
        try:
            detail = str(resp.json().get("error") or detail)
        except ValueError:
            pass
        raise OtaAuthRequiredError(detail)
    if resp.status_code != 200:
        raise OtaError(f"FS-Tech login failed (HTTP {resp.status_code}).")
    data = resp.json()
    if not data.get("token"):
        raise OtaError("FS-Tech login response did not include a session token.")
    return _write_auth_raw(
        ddir,
        token=str(data["token"]),
        origin=_origin_base(cfg["manifest_url"]),
        user=data.get("user") if isinstance(data.get("user"), dict) else None,
        expires_at=str(data.get("expiresAt") or ""),
    )


def _file_sha256(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    total = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 128)
            if not chunk:
                break
            h.update(chunk)
            total += len(chunk)
    return h.hexdigest().lower(), total


def download_update(
    company: Any | None,
    *,
    data_dir: Path | None = None,
    desktop_mode: bool = False,
    artifact_id: str | None = None,
    manifest_url: str | None = None,
    channel: str | None = None,
    current_version: str | None = None,
    actor: str | None = None,
    sys_platform: str | None = None,
    machine: str | None = None,
    timeout: float = 120.0,
) -> dict[str, Any]:
    """Download and strictly SHA-256 + byte-size verify an OTA update package."""
    if not can_install_ota(desktop_mode):
        raise OtaNotAllowedError(
            "OTA binary downloads are disabled on hosted deployments. Update hosted containers via Docker Deploy Kit."
        )
    cfg = resolve_ota_config(company, manifest_url=manifest_url, channel=channel)
    ddir = Path(data_dir) if data_dir is not None else Path(company.data_dir)
    state = _load_state(ddir)
    if not state.get("artifacts") or not state.get("latest_version") or (manifest_url and state.get("manifest_url") != cfg["manifest_url"]):
        check_for_updates(
            company,
            data_dir=ddir,
            desktop_mode=desktop_mode,
            manifest_url=cfg["manifest_url"],
            channel=cfg["channel"],
            current_version=current_version,
            actor=actor,
            sys_platform=sys_platform,
            machine=machine,
        )
        state = _load_state(ddir)

    artifacts = state.get("artifacts") or []
    artifact = select_artifact(
        artifacts,
        artifact_id=artifact_id,
        sys_platform=sys_platform,
        machine=machine,
    )
    target_url = validate_same_origin(artifact["url"], cfg["manifest_url"], label="artifact download URL")
    expected_sha = _validate_sha256(artifact["sha256"])
    expected_bytes = int(artifact.get("size_bytes") or 0)
    file_name = _safe_filename(artifact["file_name"])

    headers = {
        "User-Agent": f"FS-Corporation/{current_version or __version__}",
        "Accept": "application/octet-stream, */*",
    }
    if artifact.get("requires_auth", True):
        auth = _read_auth_raw(ddir)
        if not auth:
            raise OtaAuthRequiredError(
                "Connect your FS-Tech Downloads Vault account first to download verified releases."
            )
        if auth.get("origin") and _origin_of(target_url) != _origin_of(str(auth["origin"])):
            raise OtaAuthRequiredError(
                "Stored FS-Tech Vault session belongs to a different server origin; reconnect your account."
            )
        headers["Authorization"] = f"Bearer {auth['token']}"

    dl_dir = _downloads_dir(ddir)
    final_path = dl_dir / file_name
    part_path = dl_dir / f"{file_name}.part"

    # Fast path: already downloaded and verified on disk!
    if final_path.is_file():
        existing_sha, existing_size = _file_sha256(final_path)
        if existing_sha == expected_sha and (expected_bytes <= 0 or existing_size == expected_bytes):
            dl_record = {
                "version": str(state.get("latest_version") or ""),
                "artifact_id": artifact["id"],
                "file_name": file_name,
                "path": str(final_path),
                "sha256": existing_sha,
                "size_bytes": existing_size,
                "verified_at": _now_iso(),
                "cached": True,
            }
            state["downloaded"] = dl_record
            state["last_error"] = None
            _save_state(ddir, state)
            return dl_record

    def _record_fail(msg: str) -> None:
        if part_path.exists():
            try:
                part_path.unlink()
            except OSError:
                pass
        state["last_error"] = msg
        _save_state(ddir, state)
        _append_event(company, actor, "ota.failed", {
            "stage": "download",
            "artifact_id": artifact["id"],
            "version": str(state.get("latest_version") or ""),
            "error": msg,
        })

    try:
        with httpx.Client(timeout=timeout, follow_redirects=False) as client:
            with client.stream("GET", target_url, headers=headers) as resp:
                if resp.status_code in {301, 302, 303, 307, 308}:
                    loc = resp.headers.get("location") or ""
                    raise OtaIntegrityError(
                        f"Refused unexpected HTTP {resp.status_code} redirect during authenticated OTA download ({loc[:80]})."
                    )
                if resp.status_code in {401, 403}:
                    err_msg = f"FS-Tech Vault rejected download (HTTP {resp.status_code})."
                    try:
                        body_bytes = resp.read()
                        parsed = json.loads(body_bytes.decode("utf-8", errors="ignore"))
                        if isinstance(parsed, dict) and (parsed.get("error") or parsed.get("detail")):
                            err_msg = str(parsed.get("error") or parsed.get("detail"))
                    except Exception:
                        pass
                    if resp.status_code == 401:
                        disconnect_ota_account(ddir)
                    raise OtaAuthRequiredError(err_msg)
                if resp.status_code != 200:
                    raise OtaError(f"OTA download failed with HTTP {resp.status_code}.")

                header_sha = (resp.headers.get("x-checksum-sha256") or "").strip().lower()
                if header_sha and header_sha != expected_sha:
                    raise OtaIntegrityError(
                        f"Server X-Checksum-SHA256 ({header_sha[:16]}…) disagreed with manifest SHA-256 ({expected_sha[:16]}…)."
                    )

                hasher = hashlib.sha256()
                written = 0
                with part_path.open("wb") as out:
                    for chunk in resp.iter_bytes(chunk_size=1024 * 128):
                        if not chunk:
                            continue
                        written += len(chunk)
                        if written > MAX_DOWNLOAD_BYTES:
                            raise OtaIntegrityError(
                                f"OTA download exceeded safety limit of {MAX_DOWNLOAD_BYTES} bytes."
                            )
                        hasher.update(chunk)
                        out.write(chunk)

                actual_sha = hasher.hexdigest().lower()
                if expected_bytes > 0 and written != expected_bytes:
                    raise OtaIntegrityError(
                        f"Downloaded size mismatch: expected {expected_bytes} bytes, received {written} bytes."
                    )
                if actual_sha != expected_sha:
                    raise OtaIntegrityError(
                        f"SHA-256 checksum mismatch: expected {expected_sha}, got {actual_sha}."
                    )
    except (OtaIntegrityError, OtaAuthRequiredError, OtaError) as exc:
        _record_fail(str(exc))
        raise
    except httpx.HTTPError as exc:
        msg = f"Network error downloading OTA artifact: {exc}"
        _record_fail(msg)
        raise OtaError(msg) from exc

    os.replace(part_path, final_path)
    # Clean up stale .part or older downloaded installers so disk stays tidy
    for old in dl_dir.iterdir():
        if old.name != final_path.name and old.is_file():
            try:
                old.unlink()
            except OSError:
                pass

    dl_record = {
        "version": str(state.get("latest_version") or ""),
        "artifact_id": artifact["id"],
        "file_name": file_name,
        "path": str(final_path),
        "sha256": actual_sha,
        "size_bytes": written,
        "verified_at": _now_iso(),
        "cached": False,
    }
    state["downloaded"] = dl_record
    state["last_error"] = None
    _save_state(ddir, state)

    _append_event(company, actor, "ota.downloaded", {
        "version": dl_record["version"],
        "artifact_id": dl_record["artifact_id"],
        "file_name": dl_record["file_name"],
        "sha256": dl_record["sha256"],
        "size_bytes": dl_record["size_bytes"],
    })
    return dl_record


def _safe_extract_zip(zip_path: Path, dest_dir: Path) -> Path:
    """Extract a verified ZIP while blocking Zip-Slip path traversal."""
    if dest_dir.exists():
        shutil.rmtree(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    root_resolved = dest_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            member_path = (dest_dir / member.filename).resolve()
            if member_path != root_resolved and root_resolved not in member_path.parents:
                raise OtaIntegrityError(f"Zip-Slip path traversal detected in archive member: {member.filename!r}")
        zf.extractall(dest_dir)
    return dest_dir


def _resolve_install_plan(
    artifact_path: Path,
    *,
    data_dir: Path,
    version: str,
    sys_platform: str | None = None,
) -> dict[str, Any]:
    plat = (sys_platform or sys.platform).lower()
    suffix = artifact_path.suffix.lower()
    if plat == "darwin":
        if suffix in {".pkg", ".dmg"}:
            return {
                "kind": "macos_pkg" if suffix == ".pkg" else "macos_dmg",
                "command": ["open", str(artifact_path)],
                "instructions": (
                    "macOS Installer launched. Complete the installer prompt to upgrade FS-Corporation & API Manager "
                    "(your data folder and API keys are preserved), then reopen FS-Corporation."
                    if suffix == ".pkg"
                    else "Disk image mounted in Finder. Drag FS-Corporation.app and API Manager.app to Applications, then relaunch."
                ),
            }
    if plat.startswith("win") or plat == "cygwin":
        if suffix == ".exe":
            return {
                "kind": "windows_setup",
                "command": [str(artifact_path)],
                "instructions": (
                    "Windows Setup installer launched. Follow the wizard to upgrade in place "
                    "(your %LOCALAPPDATA%\\FS-Corporation data and API keys are preserved)."
                ),
            }
    if suffix == ".zip":
        staged_dir = _ota_dir(data_dir) / "staged" / re.sub(r"[^0-9A-Za-z._-]+", "_", version or "latest")
        open_cmd = (
            ["open", str(staged_dir)]
            if plat == "darwin"
            else (["explorer", str(staged_dir)] if plat.startswith("win") else ["xdg-open", str(staged_dir)])
        )
        return {
            "kind": "staged_zip",
            "staged_dir": str(staged_dir),
            "command": open_cmd,
            "instructions": f"Verified release archive extracted to {staged_dir}. Review and launch the updated suite.",
        }
    return {
        "kind": "open_folder",
        "command": (
            ["open", "-R", str(artifact_path)]
            if plat == "darwin"
            else (["explorer", "/select,", str(artifact_path)] if plat.startswith("win") else ["xdg-open", str(artifact_path.parent)])
        ),
        "instructions": f"Verified update package ready at {artifact_path}.",
    }


def apply_update(
    company: Any | None,
    *,
    data_dir: Path | None = None,
    desktop_mode: bool = False,
    artifact_id: str | None = None,
    dry_run: bool = False,
    actor: str | None = None,
    sys_platform: str | None = None,
    launcher: Callable[[list[str]], Any] | None = None,
) -> dict[str, Any]:
    """Re-verify SHA-256 on disk (TOCTOU defense), back up SQLite DB, and launch installer."""
    if not can_install_ota(desktop_mode):
        raise OtaNotAllowedError(
            "OTA install is disabled on hosted deployments. Update hosted containers via Docker Deploy Kit."
        )
    ddir = Path(data_dir) if data_dir is not None else Path(company.data_dir)
    state = _load_state(ddir)
    dl = state.get("downloaded")
    if not isinstance(dl, dict) or not dl.get("path"):
        raise OtaError("No verified OTA update package is downloaded yet. Download & verify an update first.")
    if artifact_id and str(dl.get("artifact_id") or "") != str(artifact_id).strip():
        raise OtaError(
            f"Downloaded artifact is {dl.get('artifact_id')!r}, not {artifact_id!r}. Download the requested artifact first."
        )

    artifact_path = Path(str(dl["path"]))
    if not artifact_path.is_file():
        raise OtaError("Previously downloaded OTA package is no longer on disk. Download it again.")

    # Strict TOCTOU re-verification right before applying!
    expected_sha = _validate_sha256(str(dl.get("sha256") or ""))
    actual_sha, actual_bytes = _file_sha256(artifact_path)
    if actual_sha != expected_sha:
        try:
            artifact_path.unlink()
        except OSError:
            pass
        state["downloaded"] = None
        state["last_error"] = "Staged OTA file failed pre-install SHA-256 re-verification and was removed."
        _save_state(ddir, state)
        _append_event(company, actor, "ota.failed", {
            "stage": "apply_verify",
            "artifact_id": dl.get("artifact_id"),
            "expected_sha256": expected_sha,
            "actual_sha256": actual_sha,
        })
        raise OtaIntegrityError(
            f"Pre-install SHA-256 verification failed (expected {expected_sha}, got {actual_sha}); file deleted."
        )

    # Automatic pre-update SQLite backup via SQLite backup API (safe inside or outside tx())
    backup_path = None
    if company is not None and hasattr(company, "backup"):
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        safe_ver = re.sub(r"[^0-9A-Za-z._-]+", "_", str(dl.get("version") or "update"))
        dest = _backups_dir(ddir) / f"company-pre-{safe_ver}-{ts}.db"
        backup_path = _create_pre_update_backup(company, dest)

    plan = _resolve_install_plan(
        artifact_path,
        data_dir=ddir,
        version=str(dl.get("version") or ""),
        sys_platform=sys_platform,
    )
    if plan["kind"] == "staged_zip" and not dry_run:
        _safe_extract_zip(artifact_path, Path(plan["staged_dir"]))

    launched = False
    if not dry_run:
        spawn = launcher or (lambda cmd: subprocess.Popen(cmd))
        spawn(plan["command"])
        launched = True

    applied_at = _now_iso()
    state["last_backup_path"] = backup_path
    state["last_applied_at"] = applied_at
    state["last_applied_version"] = str(dl.get("version") or "")
    state["last_error"] = None
    _save_state(ddir, state)

    _append_event(company, actor, "ota.applied", {
        "version": str(dl.get("version") or ""),
        "artifact_id": str(dl.get("artifact_id") or ""),
        "sha256": actual_sha,
        "size_bytes": actual_bytes,
        "backup_path": backup_path,
        "kind": plan["kind"],
        "dry_run": bool(dry_run),
    })

    return {
        "ok": True,
        "version": str(dl.get("version") or ""),
        "artifact_id": str(dl.get("artifact_id") or ""),
        "file_name": str(dl.get("file_name") or artifact_path.name),
        "path": str(artifact_path),
        "sha256": actual_sha,
        "size_bytes": actual_bytes,
        "backup_path": backup_path,
        "kind": plan["kind"],
        "command": plan["command"],
        "staged_dir": plan.get("staged_dir"),
        "instructions": plan["instructions"],
        "dry_run": bool(dry_run),
        "launched": launched,
        "applied_at": applied_at,
    }
