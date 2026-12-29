"""Owner-local 0600 API key vault (<data_dir>/secrets.env).

Keeps provider API keys strictly out of source, SQLite, prompts, HTTP responses,
browser state, and logs while letting the native desktop API Manager store,
rotate, mask, and hot-reload provider keys for the local FS-Corporation process.
"""
from __future__ import annotations

import os
import re
import stat
import tempfile
import threading
from pathlib import Path

ENV_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")

# Never allow overwriting system/process/root-auth environment variables via the key vault.
FORBIDDEN_SECRET_NAMES = frozenset({
    "PATH",
    "HOME",
    "USER",
    "SHELL",
    "LANG",
    "LC_ALL",
    "TMPDIR",
    "TEMP",
    "TMP",
    "PYTHONPATH",
    "PYTHONHOME",
    "VIRTUAL_ENV",
    "LD_PRELOAD",
    "LD_LIBRARY_PATH",
    "DYLD_LIBRARY_PATH",
    "DYLD_INSERT_LIBRARIES",
    "FS_CORP_OWNER_TOKEN",
    "FS_CORP_DATA_DIR",
    "FS_CORP_APP_ROOT",
    "FS_CORP_ALLOW_REMOTE",
})

KNOWN_PROVIDER_KEYS: tuple[tuple[str, str, str], ...] = (
    ("GEMINI_API_KEY", "Google Gemini", "gemini"),
    ("GOOGLE_API_KEY", "Google Gemini (Alt)", "gemini"),
    ("OPENAI_API_KEY", "OpenAI", "openai"),
    ("ANTHROPIC_API_KEY", "Anthropic Claude", "anthropic"),
    ("OPENROUTER_API_KEY", "OpenRouter", "openrouter"),
    ("GROQ_API_KEY", "Groq", "groq"),
    ("DEEPSEEK_API_KEY", "DeepSeek", "deepseek"),
    ("MISTRAL_API_KEY", "Mistral AI", "mistral"),
    ("XAI_API_KEY", "xAI Grok", "xai"),
    ("TOGETHER_API_KEY", "Together AI", "together"),
    ("MODEL_PROVIDER_API_KEY", "Generic OpenAI-Compatible", "openai"),
    ("CUSTOM_AGENT_API_KEY", "Custom Agent HTTP", "custom-agent"),
    ("GITHUB_TOKEN", "GitHub Personal Access Token (Private & Public Repos)", "github"),
    ("ETRADE_CONSUMER_KEY", "E*TRADE Brokerage Consumer Key (Sandbox/Live)", "etrade"),
    ("ETRADE_CONSUMER_SECRET", "E*TRADE Brokerage Consumer Secret", "etrade"),
    ("ETRADE_OAUTH_TOKEN", "E*TRADE OAuth Access Token", "etrade"),
    ("ETRADE_OAUTH_TOKEN_SECRET", "E*TRADE OAuth Token Secret", "etrade"),
    ("ALPACA_API_KEY", "Alpaca Stock & Crypto Trading API Key", "alpaca"),
    ("ALPACA_API_SECRET", "Alpaca Stock & Crypto Trading API Secret", "alpaca"),
    ("SCHWAB_APP_KEY", "Charles Schwab Trading App Key", "schwab"),
    ("SCHWAB_APP_SECRET", "Charles Schwab Trading App Secret", "schwab"),
    ("COINBASE_API_KEY", "Coinbase Advanced Trade API Key", "coinbase"),
    ("COINBASE_API_SECRET", "Coinbase Advanced Trade API Secret", "coinbase"),
    ("KRAKEN_API_KEY", "Kraken Crypto Exchange API Key", "kraken"),
    ("KRAKEN_API_SECRET", "Kraken Crypto Exchange API Secret", "kraken"),
    ("CRYPTO_EVM_RPC_URL", "EVM Crypto Wallet RPC Endpoint (Read/Broadcast)", "crypto_wallet_evm"),
    ("CRYPTO_SOLANA_RPC_URL", "Solana Wallet RPC Endpoint (Read/Broadcast)", "crypto_wallet_solana"),
)

_LOCK = threading.RLock()
_SYNC_STATE: dict[str, object] = {
    "path": None,
    "mtime_ns": None,
    "loaded_values": {},
}


def secrets_file_path(data_dir: Path) -> Path:
    explicit = (os.environ.get("FS_CORP_SECRETS_FILE") or "").strip()
    if explicit:
        return Path(explicit).expanduser()
    return Path(data_dir).expanduser() / "secrets.env"


def _all_secrets_paths(data_dir: Path) -> list[Path]:
    """Return ordered secrets files to read (host mount first, then writable data_dir vault)."""
    paths: list[Path] = []
    explicit = (os.environ.get("FS_CORP_SECRETS_FILE") or "").strip()
    if explicit:
        p = Path(explicit).expanduser()
        paths.append(p)
    local_p = Path(data_dir).expanduser() / "secrets.env"
    if not paths or str(local_p) != str(paths[0]):
        paths.append(local_p)
    return paths


def _writable_secrets_path(data_dir: Path) -> Path:
    """Return writable secrets.env path (falls back to data_dir/secrets.env if explicit mount is read-only)."""
    primary = secrets_file_path(data_dir)
    fallback = Path(data_dir).expanduser() / "secrets.env"
    if str(primary) == str(fallback):
        return primary
    try:
        if primary.exists():
            if os.access(primary, os.W_OK) and os.access(primary.parent, os.W_OK):
                return primary
            return fallback
        if primary.parent.exists() and os.access(primary.parent, os.W_OK):
            return primary
    except OSError:
        pass
    return fallback


def validate_secret_name(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("API key env var name must be a string")
    name = raw.strip().upper()
    if not ENV_NAME_RE.match(name):
        raise ValueError(
            "Key name must be uppercase letters, digits, and underscores (e.g. GEMINI_API_KEY)"
        )
    if name in FORBIDDEN_SECRET_NAMES or name.startswith(("DYLD_", "LD_", "PYTHON")):
        raise ValueError(f"Environment variable {name!r} cannot be modified via the API key vault")
    return name


def validate_secret_value(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("API key value must be a string")
    val = raw.strip()
    if not val:
        raise ValueError("API key value cannot be empty")
    if "\n" in val or "\r" in val or "\x00" in val:
        raise ValueError("API key value must be a single line without control characters")
    return val


def mask_secret(value: str | None) -> str:
    if not value:
        return ""
    s = value.strip()
    if len(s) <= 8:
        return "•" * max(6, len(s))
    return f"{s[:4]}••••{s[-4:]}"


def _parse_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    out: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        k, v = stripped.split("=", 1)
        k = k.strip()
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
            v = v[1:-1]
        try:
            valid_k = validate_secret_name(k)
        except ValueError:
            continue
        if v:
            out[valid_k] = v
    return out


def _write_env_file_atomic(path: Path, data: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = [
        "# FS-Corporation local provider API keys (owner-only 0600).",
        "# Managed by FS-Corporation API Manager. Never commit or share this file.",
    ]
    body = [f"{k}={data[k]}" for k in sorted(data)]
    content = "\n".join(header + body) + "\n"

    fd, tmp_name = tempfile.mkstemp(prefix=".secrets-", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        try:
            os.chmod(tmp_path, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.replace(tmp_path, path)
        try:
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def read_local_secrets(data_dir: Path) -> dict[str, str]:
    with _LOCK:
        merged: dict[str, str] = {}
        for p in _all_secrets_paths(data_dir):
            merged.update(_parse_env_file(p))
        return merged


def _file_sig(path: Path) -> tuple[int, int] | None:
    try:
        st = path.stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _combined_sig(data_dir: Path) -> tuple[tuple[str, tuple[int, int] | None], ...]:
    return tuple((str(p), _file_sig(p)) for p in _all_secrets_paths(data_dir))


def load_local_secrets_into_env(data_dir: Path, *, override: bool = False) -> list[str]:
    """Load keys from secrets.env vault files into os.environ, tracking vault-managed values."""
    with _LOCK:
        paths = _all_secrets_paths(data_dir)
        data: dict[str, str] = {}
        for p in paths:
            data.update(_parse_env_file(p))
        prev_vals = _SYNC_STATE.get("loaded_values")
        loaded_values: dict[str, str] = dict(prev_vals) if isinstance(prev_vals, dict) else {}
        applied: list[str] = []

        # Remove previously vault-loaded keys that were deleted from secrets.env,
        # without clobbering a host environment variable that was externally set to a different value.
        for stale, prev_val in list(loaded_values.items()):
            if stale not in data:
                if os.environ.get(stale) == prev_val:
                    os.environ.pop(stale, None)
                loaded_values.pop(stale, None)

        for k, v in data.items():
            if override or k in loaded_values or not (os.environ.get(k) or "").strip():
                os.environ[k] = v
                loaded_values[k] = v
                applied.append(k)

        _SYNC_STATE["path"] = str(data_dir)
        _SYNC_STATE["mtime_ns"] = _combined_sig(data_dir)
        _SYNC_STATE["loaded_values"] = loaded_values
        return applied


def sync_local_secrets_if_changed(data_dir: Path | None = None) -> None:
    """Hot-reload secrets.env when its mtime or size changes (no restart needed)."""
    target_dir = data_dir
    if target_dir is None:
        raw_dir = (os.environ.get("FS_CORP_DATA_DIR") or "").strip()
        if not raw_dir:
            return
        target_dir = Path(raw_dir).expanduser()
    with _LOCK:
        sig = _combined_sig(target_dir)
        if _SYNC_STATE["path"] == str(target_dir) and _SYNC_STATE["mtime_ns"] == sig:
            return
        any_present = any(item[1] is not None for item in sig)
        load_local_secrets_into_env(target_dir, override=any_present)


def set_local_secret(data_dir: Path, name: str, value: str) -> dict:
    """Save a provider API key to writable secrets.env (0600) and update current process env."""
    key_name = validate_secret_name(name)
    key_val = validate_secret_value(value)
    with _LOCK:
        path = _writable_secrets_path(data_dir)
        data = _parse_env_file(path)
        data[key_name] = key_val
        try:
            _write_env_file_atomic(path, data)
        except OSError:
            fallback = Path(data_dir).expanduser() / "secrets.env"
            if str(fallback) != str(path):
                path = fallback
                data = _parse_env_file(path)
                data[key_name] = key_val
                _write_env_file_atomic(path, data)
            else:
                raise
        os.environ[key_name] = key_val
        prev_vals = _SYNC_STATE.get("loaded_values")
        loaded_values: dict[str, str] = dict(prev_vals) if isinstance(prev_vals, dict) else {}
        loaded_values[key_name] = key_val
        _SYNC_STATE["path"] = str(data_dir)
        _SYNC_STATE["mtime_ns"] = _combined_sig(data_dir)
        _SYNC_STATE["loaded_values"] = loaded_values
    return {
        "name": key_name,
        "configured": True,
        "source": "vault",
        "masked": mask_secret(key_val),
        "path": str(path),
    }


def delete_local_secret(data_dir: Path, name: str) -> bool:
    """Remove a provider API key from writable secrets.env and process env if vault-owned."""
    key_name = validate_secret_name(name)
    with _LOCK:
        existed = False
        for path in reversed(_all_secrets_paths(data_dir)):
            data = _parse_env_file(path)
            if key_name in data:
                del data[key_name]
                try:
                    _write_env_file_atomic(path, data)
                    existed = True
                except OSError:
                    continue
        prev_vals = _SYNC_STATE.get("loaded_values")
        loaded_values: dict[str, str] = dict(prev_vals) if isinstance(prev_vals, dict) else {}
        if existed or key_name in loaded_values:
            if existed or os.environ.get(key_name) == loaded_values.get(key_name):
                os.environ.pop(key_name, None)
            loaded_values.pop(key_name, None)
        _SYNC_STATE["path"] = str(data_dir)
        _SYNC_STATE["mtime_ns"] = _combined_sig(data_dir)
        _SYNC_STATE["loaded_values"] = loaded_values
    return existed


NON_PROVIDER_SECRET_PREFIXES = (
    "GITHUB_",
    "VAPID_",
    "FS_CORP_",
    "CHATDEV_",
    "FEED_",
)


def list_api_key_inventory(data_dir: Path | None, extra_names: list[str] | tuple[str, ...] = ()) -> list[dict]:
    """Return masked inventory of known + custom LLM/Agent API key env vars (never raw secret values)."""
    vault = read_local_secrets(data_dir) if data_dir is not None else {}
    label_by_name = {k: (lbl, prov) for k, lbl, prov in KNOWN_PROVIDER_KEYS}
    ordered: list[str] = [k for k, _, _ in KNOWN_PROVIDER_KEYS]
    for name in sorted(vault):
        if name not in ordered and not name.startswith(NON_PROVIDER_SECRET_PREFIXES):
            ordered.append(name)
    for name in extra_names:
        if isinstance(name, str) and name.strip() and name.strip() not in ordered:
            ordered.append(name.strip())

    rows: list[dict] = []
    for name in ordered:
        vault_val = vault.get(name)
        env_val = (os.environ.get(name) or "").strip()
        if vault_val:
            source = "vault"
            configured = True
            masked = mask_secret(vault_val)
        elif env_val:
            source = "host_env"
            configured = True
            masked = mask_secret(env_val)
        else:
            source = "missing"
            configured = False
            masked = ""
        label, provider = label_by_name.get(name, ("Custom Credential", "openai-compatible"))
        rows.append({
            "name": name,
            "label": label,
            "provider": provider,
            "configured": configured,
            "source": source,
            "masked": masked,
        })
    return rows


def active_provider_keys(data_dir: Path | None = None, extra_names: list[str] | tuple[str, ...] = ()) -> list[dict]:
    """Return only configured provider keys (masked/non-secret metadata only) after syncing vault."""
    if data_dir is not None:
        sync_local_secrets_if_changed(data_dir)
    else:
        sync_local_secrets_if_changed()
    return [row for row in list_api_key_inventory(data_dir, extra_names=extra_names) if row["configured"]]
