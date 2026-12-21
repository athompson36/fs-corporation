#!/bin/sh
set -eu

DATA_DIR="${FS_CORP_DATA_DIR:-/Data/fs-corporation/data}"
DB_PATH="${FS_CORP_DB:-${DATA_DIR}/company.db}"
TOKEN_FILE="${FS_CORP_TOKEN_FILE:-/etc/fs-corporation/owner.token}"
COMPANION_DIST="${FS_CORP_COMPANION_DIST:-${DATA_DIR}/companion/dist}"
SCRATCH_DIR="${FS_CORP_WORKER_SCRATCH:-${DATA_DIR}/worker-scratch}"

mkdir -p "$DATA_DIR" "$SCRATCH_DIR"

# Sync the freshly built Companion PWA bundle into the Caddy web root volume.
if [ -d /src/companion/dist ] && [ -n "$COMPANION_DIST" ]; then
  mkdir -p "$COMPANION_DIST"
  rm -rf "${COMPANION_DIST:?}"/*
  cp -a /src/companion/dist/. "$COMPANION_DIST/"
fi

export FS_CORP_DATA_DIR="$DATA_DIR"
export FS_CORP_DB="$DB_PATH"

# Run Alembic migrations cleanly using explicit absolute script_location & SQLite URI.
if [ -f /src/alembic.ini ]; then
  INI_TMP="$(mktemp)"
  sed \
    -e "s|^sqlalchemy.url = .*|sqlalchemy.url = sqlite:///${DB_PATH}|" \
    -e "s|^script_location = .*|script_location = /src/alembic|" \
    /src/alembic.ini > "$INI_TMP"
  alembic -c "$INI_TMP" upgrade head
  rm -f "$INI_TMP"
fi

# Bind 0.0.0.0 inside container bridge; host port mapping restricts exposure to 127.0.0.1:8000.
# Load host env + secrets from the read-only /etc/fs-corporation mount inside Python
# (keeps secrets out of Docker Config.Env and avoids shell evaluation of secret values).
exec python - "$DB_PATH" "$TOKEN_FILE" "$DATA_DIR" <<'PY'
import os
import sys
from pathlib import Path

db_path, token_file, data_dir = sys.argv[1], sys.argv[2], sys.argv[3]

for env_file in (Path("/etc/fs-corporation/env"), Path("/etc/fs-corporation/secrets.env")):
    if not env_file.is_file():
        continue
    for raw in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        k = k.strip()
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
            v = v[1:-1]
        if k and v:
            # Explicit container env vars (like FS_CORP_FSTECH_AUTH_URL) take precedence over legacy env file
            os.environ.setdefault(k, v)

os.execvp(
    sys.executable,
    [
        sys.executable,
        "-m",
        "company.service",
        "--host",
        "0.0.0.0",
        "--port",
        "8000",
        "--allow-remote",
        "--db",
        db_path,
        "--token-file",
        token_file,
        "--data-dir",
        data_dir,
    ],
)
PY
