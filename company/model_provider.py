"""Live text & agent API providers. Credentials stay in env, never in prompts, SQLite, or browser state."""
from __future__ import annotations

import os
import re
from urllib.parse import urlsplit

import httpx

from company.local_secrets import sync_local_secrets_if_changed

OPENAI_PROVIDERS = frozenset({
    "openai",
    "openai-compatible",
    "configure-provider",
    "openrouter",
    "groq",
    "together",
    "mistral",
    "deepseek",
    "xai",
    "perplexity",
    "ollama",
    "vllm",
    "lmstudio",
    "local-openai",
    "azure-openai",
    "custom-openai",
})
ANTHROPIC_PROVIDERS = frozenset({"anthropic", "claude", "anthropic-compatible"})
GEMINI_PROVIDERS = frozenset({"gemini", "google", "google-gemini"})
CUSTOM_AGENT_PROVIDERS = frozenset({"custom-agent", "http-agent"})
LOCAL_KEYLESS_PROVIDERS = frozenset({"ollama", "vllm", "lmstudio", "local-openai"})
LIVE_PROVIDERS = OPENAI_PROVIDERS | ANTHROPIC_PROVIDERS | GEMINI_PROVIDERS | CUSTOM_AGENT_PROVIDERS
ALL_PROVIDERS = LIVE_PROVIDERS | frozenset({"mock"})

THINKING_LEVELS = ("off", "low", "medium", "high", "max")
THINKING_TOKEN_BUDGETS = {
    "off": 0,
    "low": 1024,
    "medium": 4096,
    "high": 10240,
    "max": 24576,
}

ANTHROPIC_API = "https://api.anthropic.com"
ANTHROPIC_VERSION = "2023-06-01"
GEMINI_API = "https://generativelanguage.googleapis.com/v1beta"

DEFAULT_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "openai-compatible": "https://api.openai.com/v1",
    "configure-provider": "https://api.openai.com/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "groq": "https://api.groq.com/openai/v1",
    "together": "https://api.together.xyz/v1",
    "mistral": "https://api.mistral.ai/v1",
    "deepseek": "https://api.deepseek.com/v1",
    "xai": "https://api.x.ai/v1",
    "perplexity": "https://api.perplexity.ai",
    "ollama": "http://127.0.0.1:11434/v1",
    "lmstudio": "http://127.0.0.1:1234/v1",
    "vllm": "http://127.0.0.1:8001/v1",
    "local-openai": "http://127.0.0.1:11434/v1",
    "anthropic": ANTHROPIC_API,
    "claude": ANTHROPIC_API,
    "anthropic-compatible": ANTHROPIC_API,
    "gemini": GEMINI_API,
    "google": GEMINI_API,
    "google-gemini": GEMINI_API,
}

DEFAULT_CREDENTIAL_ENVS = {
    "openai": "MODEL_PROVIDER_API_KEY",
    "openai-compatible": "MODEL_PROVIDER_API_KEY",
    "configure-provider": "MODEL_PROVIDER_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "groq": "GROQ_API_KEY",
    "together": "TOGETHER_API_KEY",
    "mistral": "MISTRAL_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "xai": "XAI_API_KEY",
    "perplexity": "MODEL_PROVIDER_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "claude": "ANTHROPIC_API_KEY",
    "anthropic-compatible": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "google": "GEMINI_API_KEY",
    "google-gemini": "GEMINI_API_KEY",
    "custom-agent": "MODEL_PROVIDER_API_KEY",
    "http-agent": "MODEL_PROVIDER_API_KEY",
}

PROVIDER_PRESETS = [
    {
        "id": "openai-gpt4o",
        "label": "OpenAI (GPT-4o / o3)",
        "provider": "openai",
        "model": "gpt-4o",
        "base_url": "https://api.openai.com/v1",
        "credential_ref": "OPENAI_API_KEY",
        "thinking_level": "medium",
        "capabilities": ["text", "code_review", "code_generation", "reasoning", "tool_use", "vision"],
        "allowed_data": ["public", "internal"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "anthropic-claude",
        "label": "Anthropic Claude",
        "provider": "anthropic",
        "model": "claude-sonnet-4-20250514",
        "base_url": "https://api.anthropic.com",
        "credential_ref": "ANTHROPIC_API_KEY",
        "thinking_level": "high",
        "capabilities": ["text", "code_review", "code_generation", "reasoning", "tool_use", "vision"],
        "allowed_data": ["public", "internal"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "google-gemini",
        "label": "Google Gemini 3.8 Flash",
        "provider": "gemini",
        "model": "gemini-3.8-flash",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "credential_ref": "GEMINI_API_KEY",
        "thinking_level": "high",
        "capabilities": ["text", "code_review", "code_generation", "reasoning", "tool_use", "vision"],
        "allowed_data": ["public", "internal"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "google-gemini-flash",
        "label": "Google Gemini 3.5 Flash",
        "provider": "gemini",
        "model": "gemini-3.5-flash",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "credential_ref": "GEMINI_API_KEY",
        "thinking_level": "medium",
        "capabilities": ["text", "code_review", "code_generation", "reasoning", "tool_use", "vision"],
        "allowed_data": ["public", "internal"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "google-gemini-3-pro",
        "label": "Google Gemini 3.1 Pro Preview",
        "provider": "gemini",
        "model": "gemini-3.1-pro-preview",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "credential_ref": "GEMINI_API_KEY",
        "thinking_level": "high",
        "capabilities": ["text", "code_review", "code_generation", "reasoning", "tool_use", "vision"],
        "allowed_data": ["public", "internal"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "google-gemini-3-flash",
        "label": "Google Gemini 3 Flash Preview",
        "provider": "gemini",
        "model": "gemini-3-flash-preview",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "credential_ref": "GEMINI_API_KEY",
        "thinking_level": "medium",
        "capabilities": ["text", "code_review", "code_generation", "reasoning", "tool_use", "vision"],
        "allowed_data": ["public", "internal"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "openrouter-agent",
        "label": "OpenRouter (Multi-Model)",
        "provider": "openrouter",
        "model": "anthropic/claude-sonnet-4",
        "base_url": "https://openrouter.ai/api/v1",
        "credential_ref": "OPENROUTER_API_KEY",
        "thinking_level": "medium",
        "capabilities": ["text", "code_review", "code_generation", "reasoning", "tool_use"],
        "allowed_data": ["public"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "groq-fast",
        "label": "Groq (Fast OpenAI-Compatible)",
        "provider": "groq",
        "model": "llama-3.3-70b-versatile",
        "base_url": "https://api.groq.com/openai/v1",
        "credential_ref": "GROQ_API_KEY",
        "thinking_level": "low",
        "capabilities": ["text", "code_review", "tool_use"],
        "allowed_data": ["public"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "deepseek-coder",
        "label": "DeepSeek",
        "provider": "deepseek",
        "model": "deepseek-reasoner",
        "base_url": "https://api.deepseek.com/v1",
        "credential_ref": "DEEPSEEK_API_KEY",
        "thinking_level": "high",
        "capabilities": ["text", "code_review", "code_generation", "reasoning"],
        "allowed_data": ["public"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "mistral-large",
        "label": "Mistral AI",
        "provider": "mistral",
        "model": "mistral-large-latest",
        "base_url": "https://api.mistral.ai/v1",
        "credential_ref": "MISTRAL_API_KEY",
        "capabilities": ["text", "code_review", "code_generation", "tool_use"],
        "allowed_data": ["public", "internal"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "xai-grok",
        "label": "xAI Grok",
        "provider": "xai",
        "model": "grok-3",
        "base_url": "https://api.x.ai/v1",
        "credential_ref": "XAI_API_KEY",
        "capabilities": ["text", "code_review", "reasoning"],
        "allowed_data": ["public"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "together-open",
        "label": "Together AI",
        "provider": "together",
        "model": "meta-llama/Llama-3.3-70B-Instruct-Turbo",
        "base_url": "https://api.together.xyz/v1",
        "credential_ref": "TOGETHER_API_KEY",
        "capabilities": ["text", "code_review", "code_generation"],
        "allowed_data": ["public"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "ollama-local",
        "label": "Ollama (Local Loopback)",
        "provider": "ollama",
        "model": "qwen2.5-coder:32b",
        "base_url": "http://127.0.0.1:11434/v1",
        "credential_ref": None,
        "capabilities": ["text", "code_review", "code_generation", "reasoning"],
        "allowed_data": ["public", "internal", "restricted"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "lmstudio-local",
        "label": "LM Studio (Local Loopback)",
        "provider": "lmstudio",
        "model": "local-model",
        "base_url": "http://127.0.0.1:1234/v1",
        "credential_ref": None,
        "capabilities": ["text", "code_review", "code_generation"],
        "allowed_data": ["public", "internal", "restricted"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "vllm-local",
        "label": "vLLM (Local OpenAI-Compatible)",
        "provider": "vllm",
        "model": "local-vllm-model",
        "base_url": "http://127.0.0.1:8001/v1",
        "credential_ref": None,
        "capabilities": ["text", "code_review", "code_generation"],
        "allowed_data": ["public", "internal", "restricted"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "custom-openai-api",
        "label": "Custom OpenAI-Compatible API",
        "provider": "openai-compatible",
        "model": "custom-model-id",
        "base_url": "https://api.example.com/v1",
        "credential_ref": "MODEL_PROVIDER_API_KEY",
        "capabilities": ["text", "code_review", "tool_use"],
        "allowed_data": ["public"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "custom-http-agent",
        "label": "Custom Agent HTTP Endpoint",
        "provider": "custom-agent",
        "model": "agent-v1",
        "base_url": "https://agent.example.com/v1/run",
        "credential_ref": "CUSTOM_AGENT_API_KEY",
        "capabilities": ["text", "tool_use", "planning"],
        "allowed_data": ["public"],
        "cents_per_1k_tokens": 0,
    },
    {
        "id": "mock-text",
        "label": "Offline Deterministic Mock",
        "provider": "mock",
        "model": "deterministic-fixture",
        "base_url": "",
        "credential_ref": None,
        "capabilities": ["text", "code_review", "code_generation", "planning"],
        "allowed_data": ["public", "internal", "restricted"],
        "cents_per_1k_tokens": 0,
    },
]

ENV_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")
FORBIDDEN_HEADER_NAMES = frozenset({
    "authorization",
    "proxy-authorization",
    "x-api-key",
    "api-key",
    "x-goog-api-key",
    "cookie",
})
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def validate_thinking_level(raw: str | None) -> str:
    """Validate reasoning/thinking level: off | low | medium | high | max."""
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return "off"
    if not isinstance(raw, str):
        raise ValueError(f"thinking_level must be one of {list(THINKING_LEVELS)}")
    level = raw.strip().lower()
    if level not in THINKING_LEVELS:
        raise ValueError(f"Unknown thinking_level {raw!r}; valid: {list(THINKING_LEVELS)}")
    return level


def validate_base_url(raw: str | None) -> str:
    """Validate an agent API base URL: HTTPS for remote hosts, HTTP allowed only for loopback."""
    if raw is None:
        return ""
    if not isinstance(raw, str):
        raise ValueError("base_url must be a string")
    url = raw.strip().rstrip("/")
    if not url:
        return ""
    try:
        parsed = urlsplit(url)
        host = parsed.hostname
    except ValueError as exc:
        raise ValueError("Invalid base_url") from exc
    if not host or parsed.username is not None or parsed.password is not None or parsed.fragment:
        raise ValueError("base_url must have a valid host and no embedded credentials or fragment")
    if parsed.scheme == "https":
        return url
    if parsed.scheme == "http" and host in LOOPBACK_HOSTS:
        return url
    raise ValueError("base_url must use https:// (http:// is allowed only for loopback 127.0.0.1/localhost/::1)")


def validate_credential_ref(raw: str | None) -> str | None:
    """Validate credential_ref as an environment variable name, rejecting accidental raw API keys."""
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise ValueError("credential_ref must be an environment variable name or null")
    cleaned = raw.strip()
    if not cleaned:
        return None
    if not ENV_NAME_RE.match(cleaned):
        raise ValueError(
            "credential_ref must be an uppercase environment variable name (e.g. OPENAI_API_KEY), "
            "never a raw API key"
        )
    return cleaned


def validate_extra_headers(raw: dict | None) -> dict[str, str]:
    """Validate optional non-secret HTTP metadata headers (e.g., HTTP-Referer, X-Title)."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("headers must be a JSON object of string key/value pairs")
    cleaned: dict[str, str] = {}
    for k, v in raw.items():
        if not isinstance(k, str) or not isinstance(v, str):
            raise ValueError("headers keys and values must be strings")
        key = k.strip()
        if not key or "\n" in key or "\r" in key or "\n" in v or "\r" in v:
            raise ValueError("Invalid header key or value")
        if key.lower() in FORBIDDEN_HEADER_NAMES:
            raise ValueError(
                f"Header {key!r} is not allowed in stored profiles; use credential_ref env vars instead"
            )
        cleaned[key] = v.strip()
    return cleaned


def _provider_error_detail(response: httpx.Response) -> str:
    try:
        payload = response.json()
        if isinstance(payload, dict):
            err = payload.get("error")
            if isinstance(err, dict) and err.get("message"):
                return str(err["message"])[:240]
            if isinstance(err, str) and err:
                return err[:240]
            if payload.get("message"):
                return str(payload["message"])[:240]
    except Exception:
        pass
    return (response.text or "")[:200].strip()


def _raise_for_provider(response: httpx.Response, provider: str, model: str) -> None:
    if response.status_code == 404:
        raise LookupError(
            f"Model {model!r} not found for {provider}; "
            "list available model ids from the provider API (see deploy/dev/README.md)"
        )
    if isinstance(response.status_code, int) and response.status_code in (400, 401, 403, 429):
        detail = _provider_error_detail(response)
        if detail:
            raise httpx.HTTPStatusError(
                f"{provider} HTTP {response.status_code}: {detail}",
                request=response.request,
                response=response,
            )
    response.raise_for_status()


def _max_tokens(profile: dict | None = None) -> int:
    if profile is not None and profile.get("max_tokens") is not None:
        val = int(profile["max_tokens"])
        if val >= 1:
            return val
    return int(os.environ.get("MODEL_PROVIDER_MAX_TOKENS") or "512")


def price_tokens(
    usage_tokens: int,
    profile: dict | None = None,
    *,
    default_rate: int | None = None,
) -> int:
    """Convert usage tokens to integer USD cents when a rate is configured; else 0."""
    if type(usage_tokens) is not int or usage_tokens < 0:
        raise ValueError("usage_tokens must be a nonnegative int")
    rate = None
    if profile is not None and profile.get("cents_per_1k_tokens") is not None:
        rate = profile.get("cents_per_1k_tokens")
    elif default_rate is not None:
        rate = default_rate
    else:
        raw = (os.environ.get("FS_CORP_MODEL_CENTS_PER_1K_TOKENS") or "").strip()
        rate = int(raw) if raw else 0
    if type(rate) is not int or rate < 0:
        raise ValueError("cents_per_1k_tokens must be a nonnegative int")
    if rate == 0:
        return 0
    return (usage_tokens * rate) // 1000


def openai_configured() -> bool:
    sync_local_secrets_if_changed()
    return bool(
        (os.environ.get("MODEL_PROVIDER_API_KEY") or "").strip()
        or (os.environ.get("OPENAI_API_KEY") or "").strip()
    )


def anthropic_configured() -> bool:
    sync_local_secrets_if_changed()
    return bool((os.environ.get("ANTHROPIC_API_KEY") or "").strip())


def gemini_configured() -> bool:
    sync_local_secrets_if_changed()
    return bool(
        (os.environ.get("GEMINI_API_KEY") or "").strip()
        or (os.environ.get("GOOGLE_API_KEY") or "").strip()
    )


def model_configured() -> bool:
    return openai_configured() or anthropic_configured() or gemini_configured()


def _openai_base_url(profile: dict | None = None) -> str:
    if profile and (profile.get("base_url") or "").strip():
        return validate_base_url(str(profile["base_url"]))
    provider = str((profile or {}).get("provider") or "openai")
    if provider in DEFAULT_BASE_URLS and provider not in {"openai", "openai-compatible", "configure-provider"}:
        return DEFAULT_BASE_URLS[provider]
    return (os.environ.get("MODEL_PROVIDER_BASE_URL") or "https://api.openai.com/v1").rstrip("/")


def _anthropic_base_url(profile: dict | None = None) -> str:
    if profile and (profile.get("base_url") or "").strip():
        return validate_base_url(str(profile["base_url"]))
    return ANTHROPIC_API


def _gemini_base_url(profile: dict | None = None) -> str:
    env_base = (os.environ.get("GEMINI_BASE_URL") or "").strip()
    if profile and (profile.get("base_url") or "").strip():
        prof_base = validate_base_url(str(profile["base_url"]))
        if env_base and prof_base == GEMINI_API:
            return validate_base_url(env_base)
        return prof_base
    if env_base:
        return validate_base_url(env_base)
    return GEMINI_API


def _credential_env(profile: dict) -> str | None:
    """Resolve the credential environment variable name for *profile*, or None if keyless local/mock."""
    provider = str(profile.get("provider") or "").strip()
    if provider == "mock":
        return None
    if "credential_ref" in profile:
        ref = profile.get("credential_ref")
        if ref is None or (isinstance(ref, str) and not ref.strip()):
            if provider in LOCAL_KEYLESS_PROVIDERS:
                return None
        elif isinstance(ref, str) and ref.strip():
            return validate_credential_ref(ref)
    if provider in LOCAL_KEYLESS_PROVIDERS:
        return None
    return DEFAULT_CREDENTIAL_ENVS.get(provider, "MODEL_PROVIDER_API_KEY")


def credential_is_configured(profile: dict) -> bool:
    """Return True if *profile* needs no key or its credential env var is non-empty."""
    sync_local_secrets_if_changed()
    env_name = _credential_env(profile)
    if env_name is None:
        return True
    if (os.environ.get(env_name) or "").strip():
        return True
    provider = str(profile.get("provider") or "")
    if provider == "openai" and env_name == "OPENAI_API_KEY":
        return bool((os.environ.get("MODEL_PROVIDER_API_KEY") or "").strip())
    if provider in GEMINI_PROVIDERS and env_name == "GEMINI_API_KEY":
        return bool((os.environ.get("GOOGLE_API_KEY") or "").strip())
    if provider in GEMINI_PROVIDERS and env_name == "GOOGLE_API_KEY":
        return bool((os.environ.get("GEMINI_API_KEY") or "").strip())
    return False


def _resolve_credential_value(profile: dict) -> str | None:
    sync_local_secrets_if_changed()
    env_name = _credential_env(profile)
    if env_name is None:
        return None
    val = (os.environ.get(env_name) or "").strip()
    provider = str(profile.get("provider") or "")
    if not val and provider == "openai" and env_name == "OPENAI_API_KEY":
        val = (os.environ.get("MODEL_PROVIDER_API_KEY") or "").strip()
    if not val and provider in GEMINI_PROVIDERS and env_name == "GEMINI_API_KEY":
        val = (os.environ.get("GOOGLE_API_KEY") or "").strip()
    if not val and provider in GEMINI_PROVIDERS and env_name == "GOOGLE_API_KEY":
        val = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not val:
        raise NotImplementedError(f"Live model requires {env_name} inside the worker boundary")
    return val


def _openai_api_key(profile: dict | None = None) -> str:
    if profile is not None:
        val = _resolve_credential_value(profile)
        return val or ""
    sync_local_secrets_if_changed()
    value = (os.environ.get("MODEL_PROVIDER_API_KEY") or os.environ.get("OPENAI_API_KEY") or "").strip()
    if not value:
        raise NotImplementedError("MODEL_PROVIDER_API_KEY is not configured")
    return value


def _anthropic_api_key(profile: dict | None = None) -> str:
    if profile is not None:
        val = _resolve_credential_value(profile)
        if not val:
            raise NotImplementedError("ANTHROPIC_API_KEY is not configured")
        return val
    sync_local_secrets_if_changed()
    value = (os.environ.get("ANTHROPIC_API_KEY") or "").strip()
    if not value:
        raise NotImplementedError("ANTHROPIC_API_KEY is not configured")
    return value


def _require_credential(profile: dict) -> str | None:
    return _resolve_credential_value(profile)


def _openai_status() -> dict:
    if not openai_configured():
        return {"configured": False, "live": False}
    try:
        with httpx.Client(timeout=15.0) as client:
            response = client.get(
                f"{_openai_base_url()}/models",
                headers={"Authorization": f"Bearer {_openai_api_key()}"},
            )
        if response.status_code == 401:
            return {"configured": True, "live": False, "error": "invalid API key", "base_url": _openai_base_url()}
        response.raise_for_status()
        return {"configured": True, "live": True, "base_url": _openai_base_url()}
    except Exception as exc:
        return {"configured": True, "live": False, "error": str(exc), "base_url": _openai_base_url()}


def _anthropic_status(*, probe: bool = False) -> dict:
    sync_local_secrets_if_changed()
    key = (os.environ.get("ANTHROPIC_API_KEY") or "").strip()
    if not key:
        return {"configured": False, "live": False}
    if not probe:
        plausible = key.startswith("sk-ant-")
        out = {"configured": True, "live": plausible}
        if not plausible:
            out["error"] = "unexpected API key format"
        return out
    try:
        with httpx.Client(timeout=15.0) as client:
            response = client.get(
                f"{ANTHROPIC_API}/v1/models",
                headers={"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION},
            )
        if response.status_code == 401:
            return {"configured": True, "live": False, "error": "invalid API key"}
        response.raise_for_status()
        models = [m.get("id") for m in response.json().get("data", []) if m.get("id")]
        return {"configured": True, "live": bool(models), "models_available": len(models)}
    except Exception as exc:
        return {"configured": True, "live": False, "error": str(exc)}


def _gemini_status(*, probe: bool = False) -> dict:
    sync_local_secrets_if_changed()
    key = (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
    if not key:
        return {"configured": False, "live": False}
    base = _gemini_base_url()
    if not probe:
        return {"configured": True, "live": True, "base_url": base}
    try:
        with httpx.Client(timeout=15.0) as client:
            response = client.get(
                f"{base}/models",
                params={"pageSize": 100},
                headers={"x-goog-api-key": key},
            )
        if response.status_code in (400, 401, 403):
            detail = _provider_error_detail(response) or "invalid API key"
            return {"configured": True, "live": False, "error": detail, "base_url": base}
        response.raise_for_status()
        models = [
            m for m in response.json().get("models", [])
            if "generateContent" in (m.get("supportedGenerationMethods") or [])
        ]
        return {"configured": True, "live": bool(models), "models_available": len(models), "base_url": base}
    except Exception as exc:
        return {"configured": True, "live": False, "error": str(exc), "base_url": base}


def status_summary(*, probe: bool = False) -> dict:
    openai = _openai_status()
    anthropic = _anthropic_status(probe=probe)
    gemini = _gemini_status(probe=probe)
    configured = openai["configured"] or anthropic["configured"] or gemini["configured"]
    live = openai.get("live") or anthropic.get("live") or gemini.get("live")
    active_providers = []
    if gemini.get("live"):
        active_providers.append("gemini")
    if anthropic.get("live"):
        active_providers.append("anthropic")
    if openai.get("live"):
        active_providers.append("openai")
    summary = {
        "configured": configured,
        "live": bool(live),
        "active_providers": active_providers,
        "openai": openai,
        "anthropic": anthropic,
        "gemini": gemini,
    }
    if openai.get("live"):
        summary["base_url"] = openai.get("base_url")
    elif gemini.get("live"):
        summary["base_url"] = gemini.get("base_url")
    return summary


def probe_profile(profile_id: str, profile: dict, *, live: bool = False) -> dict:
    """Honest readiness check for a specific agent API profile (never returns secret values)."""
    provider = str(profile.get("provider") or "")
    model = str(profile.get("model") or "")
    env_name = _credential_env(profile)
    cred_ok = credential_is_configured(profile)
    if provider == "mock":
        return {
            "profile_id": profile_id,
            "provider": provider,
            "model": model,
            "enabled": bool(profile.get("enabled")),
            "credential_ref": None,
            "credential_configured": True,
            "ready": bool(profile.get("enabled")),
            "live_checked": False,
            "detail": "Offline deterministic mock provider",
        }
    base_url = (
        _anthropic_base_url(profile)
        if provider in ANTHROPIC_PROVIDERS
        else _gemini_base_url(profile)
        if provider in GEMINI_PROVIDERS
        else _openai_base_url(profile)
        if provider in OPENAI_PROVIDERS
        else validate_base_url(profile.get("base_url") or "")
    )
    out = {
        "profile_id": profile_id,
        "provider": provider,
        "model": model,
        "base_url": base_url,
        "enabled": bool(profile.get("enabled")),
        "credential_ref": env_name,
        "credential_configured": cred_ok,
        "ready": bool(profile.get("enabled")) and cred_ok and bool(model) and not model.startswith("configure-"),
        "live_checked": False,
    }
    if not cred_ok:
        out["detail"] = f"Missing environment variable {env_name}"
        return out
    if not model or model.startswith("configure-"):
        out["detail"] = "Model id still needs a concrete model name"
        return out
    if not live:
        out["detail"] = "Configured (pass live=true to probe provider endpoint)"
        return out
    try:
        key = _resolve_credential_value(profile)
        extra = validate_extra_headers(profile.get("headers"))
        with httpx.Client(timeout=12.0) as client:
            if provider in OPENAI_PROVIDERS:
                headers = {**extra}
                if key:
                    headers["Authorization"] = f"Bearer {key}"
                resp = client.get(f"{base_url}/models", headers=headers)
            elif provider in ANTHROPIC_PROVIDERS:
                headers = {**extra, "x-api-key": key or "", "anthropic-version": ANTHROPIC_VERSION}
                resp = client.get(f"{base_url}/v1/models", headers=headers)
            elif provider in GEMINI_PROVIDERS:
                headers = {**extra, "x-goog-api-key": key or ""}
                resp = client.get(f"{base_url}/models", params={"pageSize": 100}, headers=headers)
            else:
                out["live_checked"] = False
                out["detail"] = "Custom HTTP agent endpoint configured; live probe skipped (no standard /models route)"
                return out
        out["live_checked"] = True
        if resp.status_code in (400, 401, 403):
            out["ready"] = False
            detail = _provider_error_detail(resp)
            out["detail"] = f"Provider rejected credentials (HTTP {resp.status_code})" + (f": {detail}" if detail else "")
            return out
        resp.raise_for_status()
        out["ready"] = bool(profile.get("enabled"))
        out["detail"] = f"Provider reachable (HTTP {resp.status_code})"
        return out
    except Exception as exc:
        out["live_checked"] = True
        out["ready"] = False
        out["detail"] = str(exc)
        return out


_GEMINI_VER_RE = re.compile(r"gemini-(\d+)(?:\.(\d+))?", re.IGNORECASE)


def _normalize_gemini_model(raw: str) -> str:
    m = (raw or "").strip()
    if m.startswith("models/"):
        m = m[len("models/"):]
    return m


def _gemini_model_version(model: str) -> tuple[int, int] | None:
    match = _GEMINI_VER_RE.search(model)
    if not match:
        return None
    major = int(match.group(1))
    minor = int(match.group(2)) if match.group(2) is not None else 0
    return (major, minor)


def _gemini_thinking_config(model: str, thinking: str, *, explicit: bool) -> dict | None:
    """Build current Gemini v1beta thinkingConfig without mixing thinkingLevel & thinkingBudget.

    - Gemini 3+ models use `thinkingLevel` (`MINIMAL` / `LOW` / `MEDIUM` / `HIGH`).
      Pro variants reject `MINIMAL`, so `off` maps to `LOW` on Pro and `MINIMAL` on Flash/Lite.
    - Gemini 2.5 models use `thinkingBudget` (int). `gemini-2.5-pro` rejects `0` (min 128),
      while `gemini-2.5-flash` / `flash-lite` accept `0` to disable thinking.
    - Gemini 2.0 / 1.5 non-thinking models omit `thinkingConfig` to avoid HTTP 400.
    """
    if not explicit and thinking == "off":
        return None
    lower = model.lower()
    ver = _gemini_model_version(lower)
    if ver is not None:
        major, minor = ver
        if major >= 3:
            is_pro = "pro" in lower and "flash" not in lower
            level_map = {
                "off": "LOW" if is_pro else "MINIMAL",
                "low": "LOW",
                "medium": "MEDIUM",
                "high": "HIGH",
                "max": "HIGH",
            }
            return {"thinkingLevel": level_map[thinking]}
        if major == 2 and minor >= 5:
            is_pro = "pro" in lower and "flash" not in lower
            if thinking == "off":
                budget = 128 if is_pro else 0
            else:
                budget = THINKING_TOKEN_BUDGETS[thinking]
            return {"thinkingBudget": budget}
        # Gemini 2.0 / 1.5 non-thinking models
        return None
    if thinking == "off":
        return None
    fallback = {"low": "LOW", "medium": "MEDIUM", "high": "HIGH", "max": "HIGH"}
    return {"thinkingLevel": fallback[thinking]}


def list_provider_models(
    provider: str,
    *,
    base_url: str | None = None,
    credential_ref: str | None = None,
    headers: dict | None = None,
) -> dict:
    """Query the provider's live /models endpoint and return model IDs (never returns secret values)."""
    prov = (provider or "").strip().lower()
    if prov == "mock":
        return {"ok": True, "provider": "mock", "models": ["deterministic-fixture"], "count": 1}
    profile = {
        "provider": prov,
        "base_url": base_url or "",
        "credential_ref": credential_ref,
        "headers": headers or {},
    }
    try:
        key = _resolve_credential_value(profile)
        extra = validate_extra_headers(headers)
        with httpx.Client(timeout=15.0) as client:
            if prov in GEMINI_PROVIDERS:
                url = _gemini_base_url(profile)
                resp = client.get(
                    f"{url}/models",
                    params={"pageSize": 100},
                    headers={**extra, "x-goog-api-key": key or ""},
                )
                if resp.status_code in (400, 401, 403):
                    return {"ok": False, "provider": prov, "models": [], "error": _provider_error_detail(resp) or f"HTTP {resp.status_code}"}
                resp.raise_for_status()
                raw_models = resp.json().get("models", [])
                ids = [
                    _normalize_gemini_model(str(m.get("name") or ""))
                    for m in raw_models
                    if isinstance(m, dict)
                    and "generateContent" in (m.get("supportedGenerationMethods") or [])
                    and m.get("name")
                ]
                # Sort newest Gemini generations first (3.x -> 2.5 -> 2.0 -> other)
                ids.sort(key=lambda mid: (_gemini_model_version(mid) or (0, 0), mid), reverse=True)
                return {"ok": True, "provider": prov, "models": ids, "count": len(ids), "base_url": url}
            if prov in ANTHROPIC_PROVIDERS:
                url = _anthropic_base_url(profile)
                resp = client.get(
                    f"{url}/v1/models",
                    headers={**extra, "x-api-key": key or "", "anthropic-version": ANTHROPIC_VERSION},
                )
                if resp.status_code in (400, 401, 403):
                    return {"ok": False, "provider": prov, "models": [], "error": _provider_error_detail(resp) or f"HTTP {resp.status_code}"}
                resp.raise_for_status()
                ids = sorted(str(m.get("id")) for m in resp.json().get("data", []) if isinstance(m, dict) and m.get("id"))
                return {"ok": True, "provider": prov, "models": ids, "count": len(ids), "base_url": url}
            if prov in OPENAI_PROVIDERS:
                url = _openai_base_url(profile)
                hdrs = {**extra}
                if key:
                    hdrs["Authorization"] = f"Bearer {key}"
                resp = client.get(f"{url}/models", headers=hdrs)
                if resp.status_code in (400, 401, 403):
                    return {"ok": False, "provider": prov, "models": [], "error": _provider_error_detail(resp) or f"HTTP {resp.status_code}"}
                resp.raise_for_status()
                ids = sorted(str(m.get("id")) for m in resp.json().get("data", []) if isinstance(m, dict) and m.get("id"))
                return {"ok": True, "provider": prov, "models": ids, "count": len(ids), "base_url": url}
        return {"ok": False, "provider": prov, "models": [], "error": f"Model discovery not supported for provider {prov!r}"}
    except Exception as exc:
        return {"ok": False, "provider": prov, "models": [], "error": str(exc)}


def test_api_key(env_name: str, *, provider: str | None = None, base_url: str | None = None) -> dict:
    """Live-verify an API key stored under *env_name* against its provider /models endpoint."""
    key_env = validate_credential_ref(env_name)
    if not key_env:
        return {"ok": False, "error": "Provide a valid credential env var name"}
    env_to_provider = {
        "GEMINI_API_KEY": "gemini",
        "GOOGLE_API_KEY": "gemini",
        "OPENAI_API_KEY": "openai",
        "MODEL_PROVIDER_API_KEY": "openai",
        "ANTHROPIC_API_KEY": "anthropic",
        "OPENROUTER_API_KEY": "openrouter",
        "GROQ_API_KEY": "groq",
        "DEEPSEEK_API_KEY": "deepseek",
        "MISTRAL_API_KEY": "mistral",
        "XAI_API_KEY": "xai",
        "TOGETHER_API_KEY": "together",
    }
    prov = (provider or env_to_provider.get(key_env) or "openai-compatible").strip().lower()
    res = list_provider_models(prov, base_url=base_url, credential_ref=key_env)
    return {
        "ok": bool(res.get("ok")),
        "env_name": key_env,
        "provider": prov,
        "models_available": int(res.get("count") or 0),
        "sample_models": (res.get("models") or [])[:5],
        "error": res.get("error"),
    }


def _complete_openai(
    profile_id: str, profile: dict, prompt: str, *, default_rate: int | None = None
) -> dict:
    key = _require_credential(profile)
    model = (profile.get("model") or "").strip()
    if not model or model.startswith("configure-"):
        raise NotImplementedError("Profile model id is not configured")
    base_url = _openai_base_url(profile)
    headers = validate_extra_headers(profile.get("headers"))
    if key:
        headers["Authorization"] = f"Bearer {key}"
    thinking = validate_thinking_level(profile.get("thinking_level"))
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": _max_tokens(profile),
    }
    if thinking != "off":
        body["reasoning_effort"] = "high" if thinking == "max" else thinking
    with httpx.Client(timeout=120.0) as client:
        response = client.post(
            f"{base_url}/chat/completions",
            headers=headers,
            json=body,
        )
        _raise_for_provider(response, str(profile.get("provider") or "openai"), model)
        payload = response.json()
    choice = (payload.get("choices") or [{}])[0]
    text = ((choice.get("message") or {}).get("content") or "").strip()
    usage = payload.get("usage") or {}
    usage_tokens = int(usage.get("total_tokens") or 0)
    return {
        "text": text,
        "profile_id": profile_id,
        "usage_tokens": usage_tokens,
        "cost_cents": price_tokens(usage_tokens, profile, default_rate=default_rate),
        "provider": profile.get("provider"),
        "model": model,
        "thinking_level": thinking,
    }


_ANTHROPIC_ADAPTIVE_RE = re.compile(
    r"claude-(?:sonnet|opus|haiku)-(?:[5-9](?:-|$)|4-[6-9](?:-|$))",
    re.IGNORECASE,
)


def _anthropic_uses_adaptive_thinking(model: str) -> bool:
    """Claude 4.6+ and Claude 5+ reject thinking.type='enabled' and require adaptive thinking."""
    return bool(_ANTHROPIC_ADAPTIVE_RE.search(model or ""))


def _complete_anthropic(
    profile_id: str, profile: dict, prompt: str, *, default_rate: int | None = None
) -> dict:
    key = _anthropic_api_key(profile)
    model = (profile.get("model") or "").strip()
    if not model or model.startswith("configure-"):
        raise NotImplementedError("Profile model id is not configured")
    base_url = _anthropic_base_url(profile)
    headers = {
        **validate_extra_headers(profile.get("headers")),
        "x-api-key": key,
        "anthropic-version": ANTHROPIC_VERSION,
        "content-type": "application/json",
    }
    thinking = validate_thinking_level(profile.get("thinking_level"))
    max_toks = _max_tokens(profile)
    body: dict = {
        "model": model,
        "max_tokens": max_toks,
        "messages": [{"role": "user", "content": prompt}],
    }
    if thinking != "off":
        if _anthropic_uses_adaptive_thinking(model):
            effort = {"low": "low", "medium": "medium", "high": "high", "max": "high"}.get(thinking, "medium")
            body["thinking"] = {"type": "adaptive"}
            body["output_config"] = {"effort": effort}
            if body["max_tokens"] < 2048:
                body["max_tokens"] = 2048
        else:
            budget = THINKING_TOKEN_BUDGETS[thinking]
            body["thinking"] = {"type": "enabled", "budget_tokens": budget}
            if body["max_tokens"] <= budget:
                body["max_tokens"] = budget + 1024
    with httpx.Client(timeout=120.0) as client:
        response = client.post(
            f"{base_url}/v1/messages",
            headers=headers,
            json=body,
        )
        _raise_for_provider(response, "anthropic", model)
        payload = response.json()
    parts = payload.get("content") or []
    text = "".join(
        block.get("text", "") for block in parts if isinstance(block, dict) and block.get("type") == "text"
    ).strip()
    usage = payload.get("usage") or {}
    usage_tokens = int(usage.get("input_tokens") or 0) + int(usage.get("output_tokens") or 0)
    return {
        "text": text,
        "profile_id": profile_id,
        "usage_tokens": usage_tokens,
        "cost_cents": price_tokens(usage_tokens, profile, default_rate=default_rate),
        "provider": profile.get("provider"),
        "model": model,
        "thinking_level": thinking,
    }


_GEMINI_RESOLVED_CACHE: dict[tuple[str, str], tuple[float, str]] = {}
_GEMINI_CACHE_TTL_SECONDS = 900.0
_GEMINI_NON_TEXT_TOKENS = (
    "tts", "transcribe", "whisper", "embedding", "embed", "imagen", "image",
    "veo", "audio", "realtime", "moderation", "aqa", "bisect", "robotics",
    "computer-use", "customtools",
)
_GEMINI_HINT_RE = re.compile(r"models/([a-zA-Z0-9][a-zA-Z0-9._-]{2,80})")


def clear_gemini_model_cache() -> None:
    """Clear in-memory retired-model resolution cache (safe for tests/reloads)."""
    _GEMINI_RESOLVED_CACHE.clear()


def _extract_gemini_replacement_hints(response: httpx.Response, failed_models: set[str]) -> list[str]:
    """Parse replacement model suggestions (e.g. 'use models/gemini-3.8-flash') from a 404 body."""
    detail = _provider_error_detail(response) or ""
    hints: list[str] = []
    for match in _GEMINI_HINT_RE.finditer(detail):
        cand = _normalize_gemini_model(match.group(1))
        if not cand or cand in failed_models or cand in hints:
            continue
        low = cand.lower()
        if any(tok in low for tok in _GEMINI_NON_TEXT_TOKENS):
            continue
        hints.append(cand)
    return hints


def _rank_gemini_live_candidate(model_id: str) -> tuple[int, int, tuple[int, int], int, str]:
    """Rank discovered Gemini text models: stable 3.5+/3.8 flash/pro first, preview second."""
    low = model_id.lower()
    is_stable = 0 if any(tok in low for tok in ("preview", "-exp", "experimental")) else 1
    is_not_alias = 0 if low.endswith("-latest") else 1
    ver = _gemini_model_version(low) or (0, 0)
    is_flash_or_pro = 2 if ("flash" in low and "lite" not in low) else (1 if "pro" in low else 0)
    return (is_stable, is_not_alias, ver, is_flash_or_pro, low)


def _discover_gemini_live_replacements(
    client: httpx.Client,
    base_url: str,
    headers: dict[str, str],
    failed_models: set[str],
    *,
    limit: int = 3,
) -> list[str]:
    """Query Gemini /models on the active client and return top text-capable replacements."""
    try:
        cat_resp = client.get(
            f"{base_url}/models",
            params={"pageSize": 100},
            headers={k: v for k, v in headers.items() if k.lower() != "content-type"},
        )
        if cat_resp.status_code >= 400:
            return []
        raw_models = cat_resp.json().get("models", [])
    except Exception:
        return []
    candidates: list[str] = []
    for item in raw_models:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        if "generateContent" not in (item.get("supportedGenerationMethods") or []):
            continue
        mid = _normalize_gemini_model(str(item["name"]))
        low = mid.lower()
        if not mid or mid in failed_models or "gemini-" not in low:
            continue
        if any(tok in low for tok in _GEMINI_NON_TEXT_TOKENS):
            continue
        candidates.append(mid)
    candidates.sort(key=_rank_gemini_live_candidate, reverse=True)
    return candidates[:limit]


def _build_gemini_body(active_model: str, profile: dict, prompt: str) -> tuple[dict, str]:
    thinking = validate_thinking_level(profile.get("thinking_level"))
    max_toks = _max_tokens(profile)
    gen_cfg: dict = {"maxOutputTokens": max_toks}
    response_mime = (profile.get("response_mime_type") or "").strip()
    if response_mime:
        gen_cfg["responseMimeType"] = response_mime
    think_cfg = _gemini_thinking_config(active_model, thinking, explicit="thinking_level" in profile)
    if think_cfg is not None:
        gen_cfg["thinkingConfig"] = think_cfg
        budget = think_cfg.get("thinkingBudget")
        if isinstance(budget, int) and budget > 0 and gen_cfg["maxOutputTokens"] <= budget:
            gen_cfg["maxOutputTokens"] = budget + max_toks
        level = think_cfg.get("thinkingLevel")
        if isinstance(level, str):
            # Gemini 3+ counts thinking tokens within maxOutputTokens; ensure enough headroom so answers are never empty.
            min_headroom = {"MINIMAL": 1024, "LOW": 2048, "MEDIUM": 4096, "HIGH": 8192}.get(level, 2048)
            if gen_cfg["maxOutputTokens"] < min_headroom:
                gen_cfg["maxOutputTokens"] = min_headroom
    body: dict = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": gen_cfg,
    }
    sys_inst = (profile.get("system_instruction") or "").strip()
    if sys_inst:
        body["systemInstruction"] = {"parts": [{"text": sys_inst}]}
    return body, thinking


def _complete_gemini(
    profile_id: str, profile: dict, prompt: str, *, default_rate: int | None = None
) -> dict:
    import time as _time

    key = _require_credential(profile)
    requested_model = _normalize_gemini_model(str(profile.get("model") or ""))
    if not requested_model or requested_model.startswith("configure-"):
        raise NotImplementedError("Profile model id is not configured")
    base_url = _gemini_base_url(profile)
    headers = {
        **validate_extra_headers(profile.get("headers")),
        "x-goog-api-key": key or "",
        "content-type": "application/json",
    }

    cache_key = (base_url, requested_model)
    cached = _GEMINI_RESOLVED_CACHE.get(cache_key)
    active_model = requested_model
    if cached and (_time.monotonic() - cached[0]) < _GEMINI_CACHE_TTL_SECONDS:
        active_model = cached[1]

    failed_models: set[str] = set()
    response: httpx.Response | None = None
    thinking = validate_thinking_level(profile.get("thinking_level"))

    with httpx.Client(timeout=120.0) as client:
        attempt_queue: list[str] = [active_model]
        if active_model != requested_model:
            attempt_queue.append(requested_model)
        discovered_already = False

        idx = 0
        while idx < len(attempt_queue):
            cand_model = attempt_queue[idx]
            idx += 1
            if cand_model in failed_models:
                continue
            body, thinking = _build_gemini_body(cand_model, profile, prompt)
            response = client.post(
                f"{base_url}/models/{cand_model}:generateContent",
                headers=headers,
                json=body,
            )
            if response.status_code == 404:
                failed_models.add(cand_model)
                # 1) Honor Google's direct replacement hint in the 404 message (e.g. models/gemini-3.8-flash)
                for hint in _extract_gemini_replacement_hints(response, failed_models):
                    if hint not in attempt_queue:
                        attempt_queue.append(hint)
                # 2) Query live /models catalog once if needed
                if not discovered_already and idx >= len(attempt_queue):
                    discovered_already = True
                    for discovered in _discover_gemini_live_replacements(
                        client, base_url, headers, failed_models
                    ):
                        if discovered not in attempt_queue:
                            attempt_queue.append(discovered)
                continue
            active_model = cand_model
            _raise_for_provider(response, "gemini", active_model)
            break
        else:
            assert response is not None
            _raise_for_provider(response, "gemini", requested_model)

        assert response is not None
        payload = response.json()

    if active_model != requested_model:
        _GEMINI_RESOLVED_CACHE[cache_key] = (_time.monotonic(), active_model)

    feedback = payload.get("promptFeedback") or {}
    if feedback.get("blockReason") and not (payload.get("candidates") or []):
        raise ValueError(f"Gemini blocked prompt: {feedback['blockReason']}")
    candidates = payload.get("candidates") or [{}]
    parts = ((candidates[0].get("content") or {}).get("parts") or [])
    answer_parts = [
        str(p.get("text") or "")
        for p in parts
        if isinstance(p, dict) and p.get("text") and not p.get("thought")
    ]
    if not answer_parts:
        answer_parts = [
            str(p.get("text") or "")
            for p in parts
            if isinstance(p, dict) and p.get("text")
        ]
    text = "".join(answer_parts).strip()
    usage = payload.get("usageMetadata") or {}
    thoughts_tokens = int(usage.get("thoughtsTokenCount") or 0)
    usage_tokens = int(usage.get("totalTokenCount") or 0)
    if usage_tokens == 0:
        usage_tokens = (
            int(usage.get("promptTokenCount") or 0)
            + int(usage.get("candidatesTokenCount") or 0)
            + thoughts_tokens
        )
    out = {
        "text": text,
        "profile_id": profile_id,
        "usage_tokens": usage_tokens,
        "thoughts_tokens": thoughts_tokens,
        "cost_cents": price_tokens(usage_tokens, profile, default_rate=default_rate),
        "provider": profile.get("provider"),
        "model": active_model,
        "thinking_level": thinking,
    }
    if active_model != requested_model:
        out["resolved_model"] = active_model
        out["auto_resolved_from"] = requested_model
    return out


def _complete_custom_agent(
    profile_id: str, profile: dict, prompt: str, *, default_rate: int | None = None
) -> dict:
    key = _require_credential(profile)
    base_url = validate_base_url(profile.get("base_url") or "")
    if not base_url:
        raise NotImplementedError("Custom agent profile requires a valid base_url")
    model = (profile.get("model") or "agent").strip()
    thinking = validate_thinking_level(profile.get("thinking_level"))
    headers = {**validate_extra_headers(profile.get("headers")), "content-type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    body = {
        "model": model,
        "prompt": prompt,
        "max_tokens": _max_tokens(profile),
        "thinking_level": thinking,
    }
    with httpx.Client(timeout=120.0) as client:
        response = client.post(base_url, headers=headers, json=body)
        _raise_for_provider(response, str(profile.get("provider") or "custom-agent"), model)
        payload = response.json()
    text = str(
        payload.get("text")
        or payload.get("content")
        or payload.get("output")
        or payload.get("response")
        or ""
    ).strip()
    usage_tokens = int(payload.get("usage_tokens") or 0)
    return {
        "text": text,
        "profile_id": profile_id,
        "usage_tokens": usage_tokens,
        "cost_cents": price_tokens(usage_tokens, profile, default_rate=default_rate),
        "provider": profile.get("provider"),
        "model": model,
        "thinking_level": thinking,
    }


def complete(
    profile_id: str,
    profile: dict,
    prompt: str,
    *,
    default_rate: int | None = None,
) -> dict:
    if profile.get("provider") == "mock":
        raise ValueError("Use invoke_model mock path for mock provider")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Prompt required")
    provider = profile.get("provider")
    if provider in OPENAI_PROVIDERS:
        return _complete_openai(profile_id, profile, prompt, default_rate=default_rate)
    if provider in ANTHROPIC_PROVIDERS:
        return _complete_anthropic(profile_id, profile, prompt, default_rate=default_rate)
    if provider in GEMINI_PROVIDERS:
        return _complete_gemini(profile_id, profile, prompt, default_rate=default_rate)
    if provider in CUSTOM_AGENT_PROVIDERS:
        return _complete_custom_agent(profile_id, profile, prompt, default_rate=default_rate)
    raise NotImplementedError(f"Unsupported model provider: {provider}")
