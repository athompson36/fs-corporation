"""Native FS-Tech.io SSO authentication & RBAC bridge for FS-Corporation.

Validates live fs-tech.io session tokens (via HttpOnly cookie or Bearer header)
against the configured fs-tech.io control plane (`FS_CORP_FSTECH_AUTH_URL`) and
maps verified fs-tech.io permissions directly to FS-Corporation CEO Desk rights:

- `effectiveRole == "admin"` (fs-tech.io Full Admin or explicitly assigned Admin)
  -> full CEO authority (`principal_id = company.ceo`, `scopes = ["*"]`).
- `effectiveRole == "read_only"` (fs-tech.io Read-Only Admin or assigned Read-Only)
  -> strictly read-only scopes (`PAIRING_READ_ONLY_SCOPES`) plus HTTP-level
     rejection of all mutating requests.
- `effectiveRole == "none"`, suspended, disabled, invalid, or unreachable
  -> fail closed (401 / 403).
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from typing import Any

from company.schema import PAIRING_READ_ONLY_SCOPES

FSTECH_COOKIE_NAME = "fstech_corp_session"
_VERIFY_CACHE_TTL_SEC = 8.0


class FsTechAuthUnavailableError(RuntimeError):
    """Raised when fs-tech.io auth is not configured or unreachable."""


class FsTechAccessDeniedError(PermissionError):
    """Raised when an fs-tech.io user is authenticated but not assigned access."""


class FsTechCredentialsError(PermissionError):
    """Raised when fs-tech.io login credentials are invalid."""


def _token_cache_key(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class FsTechAuthClient:
    """Fail-closed server-to-server client for fs-tech.io session verification."""

    def __init__(
        self,
        auth_url: str | None = None,
        public_url: str | None = None,
        *,
        cache_ttl_sec: float = _VERIFY_CACHE_TTL_SEC,
        timeout_sec: float = 4.0,
    ) -> None:
        raw_url = (
            auth_url
            if auth_url is not None
            else os.environ.get("FS_CORP_FSTECH_AUTH_URL", "")
        )
        raw_pub = (
            public_url
            if public_url is not None
            else os.environ.get("FS_CORP_FSTECH_PUBLIC_URL", "https://fs-tech.io")
        )
        self.auth_url = str(raw_url or "").strip().rstrip("/")
        self.public_url = str(raw_pub or "https://fs-tech.io").strip().rstrip("/")
        self.cache_ttl_sec = max(0.0, float(cache_ttl_sec))
        self.timeout_sec = max(0.5, float(timeout_sec))
        self._lock = threading.Lock()
        self._cache: dict[str, tuple[float, dict[str, Any] | None, str | None]] = {}

    @property
    def enabled(self) -> bool:
        return bool(self.auth_url)

    def _http_json(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
        bearer: str | None = None,
    ) -> tuple[int, dict[str, Any]]:
        url = f"{self.auth_url}{path}"
        headers = {"Accept": "application/json"}
        data_bytes = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data_bytes = json.dumps(body).encode("utf-8")
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        req = urllib.request.Request(
            url, data=data_bytes, headers=headers, method=method.upper()
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                try:
                    parsed = json.loads(raw) if raw else {}
                except json.JSONDecodeError:
                    parsed = {}
                return int(resp.status), parsed if isinstance(parsed, dict) else {}
        except urllib.error.HTTPError as exc:
            try:
                raw = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
            finally:
                exc.close()
            try:
                parsed = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                parsed = {}
            return int(exc.code), parsed if isinstance(parsed, dict) else {}
        except (urllib.error.URLError, TimeoutError, OSError):
            return 0, {}

    def invalidate(self, token: str | None) -> None:
        if not token:
            return
        key = _token_cache_key(token)
        with self._lock:
            self._cache.pop(key, None)

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()

    def _map_verified_payload(
        self, payload: dict[str, Any], ceo_actor: str
    ) -> tuple[dict[str, Any] | None, str | None]:
        if not payload.get("authenticated"):
            return None, None
        user = payload.get("user") if isinstance(payload.get("user"), dict) else {}
        access = payload.get("access") if isinstance(payload.get("access"), dict) else {}
        effective = str(access.get("effectiveRole") or "none").strip().lower()
        allowed = bool(access.get("allowed"))
        username = str(user.get("username") or user.get("id") or "user").strip()
        display_name = str(user.get("displayName") or username).strip()

        if not allowed or effective not in ("admin", "read_only"):
            source = str(access.get("source") or "")
            if source == "disabled":
                return None, "FS-Corporation access via fs-tech.io is currently disabled."
            if source == "suspended":
                return None, "This fs-tech.io account is suspended."
            return (
                None,
                f"FS-Tech.io account @{username} does not have FS-Corporation CEO Desk access. "
                "Ask an fs-tech.io administrator to assign Read-Only or Admin access.",
            )

        fstech_user = {
            "id": user.get("id"),
            "username": username,
            "display_name": display_name,
            "role": user.get("role"),
            "effective_role": effective,
            "source": access.get("source"),
            "label": access.get("label"),
        }

        if effective == "admin":
            return (
                {
                    "principal_id": ceo_actor,
                    "kind": "owner",
                    "scopes": ["*"],
                    "access_level": "admin",
                    "auth_provider": "fs-tech.io",
                    "fstech_user": fstech_user,
                },
                None,
            )

        return (
            {
                "principal_id": f"fstech-readonly:{username}",
                "kind": "fstech_readonly",
                "scopes": list(PAIRING_READ_ONLY_SCOPES),
                "access_level": "read_only",
                "auth_provider": "fs-tech.io",
                "fstech_user": fstech_user,
            },
            None,
        )

    def verify_session(
        self,
        token: str | None,
        *,
        ceo_actor: str = "human-ceo",
        bypass_cache: bool = False,
    ) -> tuple[dict[str, Any] | None, str | None]:
        """Return (identity_dict | None, denied_reason | None). Always fails closed."""
        raw = str(token or "").strip()
        if not self.enabled or not raw:
            return None, None

        key = _token_cache_key(raw)
        now = time.monotonic()
        if not bypass_cache and self.cache_ttl_sec > 0:
            with self._lock:
                cached = self._cache.get(key)
                if cached and now < cached[0]:
                    return cached[1], cached[2]

        status, payload = self._http_json(
            "POST", "/api/v1/corp-demo/verify", body={"token": raw}
        )
        if status != 200:
            # Fail closed on 401, 403, 5xx, or unreachable auth server
            with self._lock:
                self._cache.pop(key, None)
            return None, None

        ident, denied_reason = self._map_verified_payload(payload, ceo_actor)
        if self.cache_ttl_sec > 0:
            with self._lock:
                # Bound cache size to avoid unbounded memory growth
                if len(self._cache) >= 512:
                    self._cache.clear()
                self._cache[key] = (now + self.cache_ttl_sec, ident, denied_reason)
        return ident, denied_reason

    def login(
        self,
        identifier: str,
        password: str,
        *,
        ceo_actor: str = "human-ceo",
    ) -> tuple[str, dict[str, Any]]:
        """Authenticate against fs-tech.io and return (session_token, mapped_identity)."""
        if not self.enabled:
            raise FsTechAuthUnavailableError(
                "FS-Tech.io authentication is not configured on this server."
            )
        clean_id = str(identifier or "").strip()
        clean_pw = str(password or "")
        if not clean_id or not clean_pw:
            raise FsTechCredentialsError("Username/email and password are required.")

        status, payload = self._http_json(
            "POST",
            "/api/v1/auth/login",
            body={"identifier": clean_id, "email": clean_id, "password": clean_pw},
        )
        if status == 0 or status >= 500:
            raise FsTechAuthUnavailableError(
                "Could not reach the fs-tech.io authentication service."
            )
        if status in (400, 401, 403):
            raise FsTechCredentialsError(
                str(payload.get("error") or "Invalid fs-tech.io username/email or password.")
            )
        if status != 200 or not payload.get("token"):
            raise FsTechAuthUnavailableError(
                "Unexpected response from fs-tech.io authentication service."
            )

        session_token = str(payload["token"]).strip()
        ident, denied_reason = self.verify_session(
            session_token, ceo_actor=ceo_actor, bypass_cache=True
        )
        if denied_reason:
            raise FsTechAccessDeniedError(denied_reason)
        if not ident:
            raise FsTechAccessDeniedError(
                "Your fs-tech.io account is not authorized for FS-Corporation access."
            )
        return session_token, ident
