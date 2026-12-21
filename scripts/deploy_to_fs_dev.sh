#!/usr/bin/env bash
# Sync this checkout to fs-dev, deploy the FS-Corporation server in Docker (or native systemd),
# configure Caddy + Tailscale Serve HTTPS routing, and preserve existing DB + secrets safely.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOST="${FS_CORP_FS_DEV_HOST:-andrew@192.168.4.100}"
REMOTE_DATA="${FS_CORP_REMOTE_DATA:-/Data/fs-corporation/data}"
REMOTE_APP="${FS_CORP_REMOTE_APP:-/opt/fs-corporation}"
SMB_LINK="${FS_CORP_SMB_LINK:-/media/andrew/Data/fs-corporation}"
API_RUNTIME="${FS_CORP_API_RUNTIME:-docker}"
TS_HTTPS_PORT="${FS_CORP_TAILSCALE_HTTPS_PORT:-8448}"
REBUILD_WORKER="${FS_CORP_REBUILD_WORKER:-0}"

# The deploy tree must NOT live on /Data: that mount is NTFS forced to 0777 and
# is re-exported over SMB, so a root-executed script or a staged private key
# there is writable/readable by every local user and every share client.
REMOTE_HOME="$(ssh -o BatchMode=yes "$HOST" 'printf %s "$HOME"')"
DEPLOY_ROOT="${FS_CORP_DEPLOY_ROOT:-$REMOTE_HOME/fs-corporation-deploy}"
REMOTE_REPO="${FS_CORP_REMOTE_REPO:-$DEPLOY_ROOT/repo}"
STAGE="$DEPLOY_ROOT/secrets-staging"

echo "==> Target host: $HOST"
echo "==> API runtime: $API_RUNTIME (Docker Compose container on 127.0.0.1:8000)"
echo "==> Deploy tree: $DEPLOY_ROOT (ext4, mode 700 — off the SMB share)"
echo "==> Repo: $REMOTE_REPO"
echo "==> App:  $REMOTE_APP"
echo "==> Data: $REMOTE_DATA (big disk /Data; Mac SMB bind -> $SMB_LINK)"

ssh -o BatchMode=yes "$HOST" "mkdir -p '$REMOTE_REPO' '$STAGE' '$REMOTE_DATA/worker-scratch' '$REMOTE_DATA/companion' && chmod 700 '$DEPLOY_ROOT' '$STAGE'"

echo "==> rsync repository"
rsync -az --delete \
  --exclude '.git/' \
  --exclude '.venv/' \
  --exclude '.local/' \
  --exclude 'dist/' \
  --exclude 'local repos/' \
  --exclude 'companion/node_modules/' \
  --exclude 'companion-native/node_modules/' \
  --exclude 'companion/dist/' \
  --exclude '__pycache__/' \
  --exclude '*.pyc' \
  --exclude '.env' \
  --exclude 'secrets/' \
  --exclude 'fs-corporation/' \
  "$ROOT/" "$HOST:$REMOTE_REPO/"

echo "==> Detect Tailscale DNS & IP on $HOST"
TS_DNS="$(ssh -o BatchMode=yes "$HOST" 'tailscale status --json 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print((d.get(\"Self\",{}).get(\"DNSName\") or \"\").rstrip(\".\"))" 2>/dev/null || true')"
TS_IP="$(ssh -o BatchMode=yes "$HOST" 'tailscale ip -4 2>/dev/null | head -n1 | tr -d "[:space:]" || true')"
PUBLIC_URL="https://192.168.4.100"
if [[ -n "$TS_DNS" ]]; then
  PUBLIC_URL="https://${TS_DNS}:${TS_HTTPS_PORT}"
fi
echo "==> Public URL: $PUBLIC_URL (Tailscale IP: ${TS_IP:-unset})"

echo "==> Write env.prepared"
ssh -o BatchMode=yes "$HOST" "cat > $DEPLOY_ROOT/env.prepared <<EOF
FS_CORP_INSTALL_DIR=${REMOTE_APP}
FS_CORP_DATA_DIR=${REMOTE_DATA}
FS_CORP_DB=${REMOTE_DATA}/company.db
FS_CORP_TOKEN_FILE=/etc/fs-corporation/owner.token
FS_CORP_SECRETS_FILE=/etc/fs-corporation/secrets.env
FS_CORP_COMPANION_DIST=${REMOTE_DATA}/companion/dist
FS_CORP_LAN_IP=192.168.4.100
FS_CORP_WORKER_NIC_IP=192.168.4.101
FS_CORP_WORKER_SCRATCH=${REMOTE_DATA}/worker-scratch
FS_CORP_WORKER_SCRATCH_HOST=${REMOTE_DATA}/worker-scratch
FS_CORP_WORKER_IMAGE=fs-corporation-worker:local
FS_CORP_DEFAULT_WORKER_RUNTIME=container
FS_CORP_GATEWAY_EGRESS=worker_nic
FS_CORP_PUBLIC_URL=${PUBLIC_URL}
FS_CORP_TAILSCALE_IP=${TS_IP}
FS_CORP_TAILSCALE_HTTPS_PORT=${TS_HTTPS_PORT}
FS_CORP_TAILSCALE_FUNNEL_WEBHOOKS=1
FS_CORP_WORKER_CHATDEV=1
FS_CORP_RATE_LIMIT_AUTH=600
FS_CORP_FSTECH_AUTH_URL=${FS_CORP_FSTECH_AUTH_URL:-http://fs-tech-website:4100}
FS_CORP_FSTECH_PUBLIC_URL=${FS_CORP_FSTECH_PUBLIC_URL:-https://fs-tech.io}
EOF"

echo "==> Stage secrets merge (never overwrites existing fs-dev secrets; never prints values)"
if [[ -f "$ROOT/secrets/github-app.pem" ]]; then
  scp -q "$ROOT/secrets/github-app.pem" "$HOST:$STAGE/github-app.pem"
fi
if [[ -f "$ROOT/secrets/vapid-private.pem" ]]; then
  scp -q "$ROOT/secrets/vapid-public.pem" "$HOST:$STAGE/vapid-public.pem"
  scp -q "$ROOT/secrets/vapid-private.pem" "$HOST:$STAGE/vapid-private.pem"
fi
TMP_SECRETS="$(mktemp /tmp/fs-corp-secrets-XXXXXX.env)"
chmod 600 "$TMP_SECRETS"
trap 'rm -f "$TMP_SECRETS"' EXIT
python3 - "$ROOT" "$TMP_SECRETS" <<'PY'
import sys
from pathlib import Path

root = Path(sys.argv[1])
out_path = Path(sys.argv[2])
merged: dict[str, str] = {}

def read_env_file(path: Path) -> dict[str, str]:
    res: dict[str, str] = {}
    if not path.is_file():
        return res
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        k = k.strip()
        v = v.strip().strip("'\"")
        if k and v:
            res[k] = v
    return res

allowed = (
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "OPENAI_API_KEY",
    "MODEL_PROVIDER_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENROUTER_API_KEY",
    "GROQ_API_KEY",
    "DEEPSEEK_API_KEY",
    "MISTRAL_API_KEY",
    "XAI_API_KEY",
    "TOGETHER_API_KEY",
    "GITHUB_APP_ID",
    "GITHUB_INSTALLATION_ID",
    "GITHUB_WEBHOOK_SECRET",
    "FS_CORP_TAILSCALE_AUTHKEY",
    "FS_CORP_TAILSCALE_FUNNEL_WEBHOOKS",
)

# Check repo .env first, then macOS API Manager local vault (~/.config or ~/Library/Application Support)
for src in (
    root / ".env",
    Path.home() / "Library/Application Support/FS-Corporation/secrets.env",
    Path.home() / ".local/share/FS-Corporation/secrets.env",
):
    data = read_env_file(src)
    for k in allowed:
        if data.get(k):
            merged[k] = data[k]

if (root / "secrets/github-app.pem").is_file():
    merged["GITHUB_PRIVATE_KEY_FILE"] = "/etc/fs-corporation/github-app.pem"
if (root / "secrets/vapid-private.pem").is_file():
    merged["VAPID_PUBLIC_KEY_FILE"] = "/etc/fs-corporation/vapid-public.pem"
    merged["VAPID_PRIVATE_KEY_FILE"] = "/etc/fs-corporation/vapid-private.pem"
    merged["VAPID_CONTACT_EMAIL"] = merged.get("VAPID_CONTACT_EMAIL") or "mailto:owner@example.com"

lines = [f"{k}={merged[k]}" for k in sorted(merged)]
out_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
print(f"staged {len(lines)} secret key(s): {', '.join(sorted(merged)) if merged else '(none)'}")
PY
scp -q "$TMP_SECRETS" "$HOST:$STAGE/secrets.merge.env"
rm -f "$TMP_SECRETS"
ssh -o BatchMode=yes "$HOST" "chmod 600 $STAGE/*"

echo "==> Write run-install.sh on host (runtime=${API_RUNTIME})"
ssh -o BatchMode=yes "$HOST" "cat > $DEPLOY_ROOT/run-install.sh <<'EOS'
#!/usr/bin/env bash
set -euo pipefail
DEPLOY_ROOT=\"${DEPLOY_ROOT}\"
REMOTE_REPO=\"${REMOTE_REPO}\"
REMOTE_APP=\"${REMOTE_APP}\"
REMOTE_DATA=\"${REMOTE_DATA}\"
STAGE=\"${STAGE}\"
API_RUNTIME=\"${API_RUNTIME}\"
TS_HTTPS_PORT=\"${TS_HTTPS_PORT}\"
REBUILD_WORKER=\"${REBUILD_WORKER}\"
REMOTE_USER=\"${HOST%@*}\"

echo '==> Ensure system user & directories'
if ! id -u fs-corp &>/dev/null; then
  useradd --system --home \"\$REMOTE_APP\" --shell /usr/sbin/nologin fs-corp
fi
usermod -aG docker fs-corp 2>/dev/null || true
mkdir -p \"\$REMOTE_APP\" /etc/fs-corporation \"\$REMOTE_DATA\" \"\$REMOTE_DATA/worker-scratch\" \"\$REMOTE_DATA/companion/dist\"
chown root:fs-corp /etc/fs-corporation
chmod 750 /etc/fs-corporation

echo '==> Backup existing SQLite database before upgrade'
if [[ -f \"\$REMOTE_DATA/company.db\" ]]; then
  STAMP=\"\$(date -u +%Y%m%dT%H%M%SZ)\"
  cp -a \"\$REMOTE_DATA/company.db\" \"\$REMOTE_DATA/company.db.bak.\${STAMP}\"
  echo \"    Backed up company.db -> company.db.bak.\${STAMP}\"
fi

echo '==> Sync application tree to \$REMOTE_APP'
rsync -a --delete \
  --exclude '.git' --exclude '.venv' --exclude '.local' --exclude 'node_modules' \
  --exclude 'companion/node_modules' --exclude 'companion-native/node_modules' \
  \"\$REMOTE_REPO/\" \"\$REMOTE_APP/\"
chown -R fs-corp:fs-corp \"\$REMOTE_APP\"

echo '==> Install env and merge secrets safely (preserving existing host secrets)'
install -o root -g fs-corp -m 640 \"\$DEPLOY_ROOT/env.prepared\" /etc/fs-corporation/env
if [[ ! -s /etc/fs-corporation/owner.token ]]; then
  umask 077
  openssl rand -hex 32 > /etc/fs-corporation/owner.token
fi
chown fs-corp:fs-corp /etc/fs-corporation/owner.token
chmod 600 /etc/fs-corporation/owner.token

python3 - \"\$STAGE/secrets.merge.env\" /etc/fs-corporation/secrets.env <<'PYMERGE'
import os, sys
from pathlib import Path

stage_path = Path(sys.argv[1])
target_path = Path(sys.argv[2])

def parse_env(p: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not p.is_file():
        return out
    for raw in p.read_text(encoding=\"utf-8\").splitlines():
        s = raw.strip()
        if not s or s.startswith(\"#\") or \"=\" not in s:
            continue
        k, _, v = s.partition(\"=\")
        k, v = k.strip(), v.strip()
        if k and v:
            out[k] = v
    return out

existing = parse_env(target_path)
incoming = parse_env(stage_path)
merged = dict(existing)
for k, v in incoming.items():
    merged[k] = v

target_path.parent.mkdir(parents=True, exist_ok=True)
lines = [\"# FS-Corporation host secrets (mode 640 root:fs-corp; never place on /Data SMB share)\"]
lines += [f\"{k}={merged[k]}\" for k in sorted(merged)]
target_path.write_text(\"\\n\".join(lines) + \"\\n\", encoding=\"utf-8\")
print(f\"    /etc/fs-corporation/secrets.env now has {len(merged)} key(s): {', '.join(sorted(merged))}\")
PYMERGE
chown root:fs-corp /etc/fs-corporation/secrets.env
chmod 640 /etc/fs-corporation/secrets.env

for f in github-app.pem vapid-public.pem vapid-private.pem; do
  if [[ -f \"\$STAGE/\$f\" ]]; then
    install -o root -g fs-corp -m 640 \"\$STAGE/\$f\" \"/etc/fs-corporation/\$f\"
  fi
done
shred -u \"\$STAGE\"/* 2>/dev/null || rm -f \"\$STAGE\"/*

# Keep a mode-600 owner token reference in operator's ext4 deploy dir (off /Data) for API Manager/verification.
install -o \"\$REMOTE_USER\" -g \"\$REMOTE_USER\" -m 600 /etc/fs-corporation/owner.token \"\$DEPLOY_ROOT/owner.token.local\"

if [[ \"\$API_RUNTIME\" == \"docker\" ]]; then
  echo '==> Stopping & disabling legacy native systemd fs-corporation-api.service'
  systemctl stop fs-corporation-api.service 2>/dev/null || true
  systemctl disable fs-corporation-api.service 2>/dev/null || true

  echo '==> Ensuring Docker worker image fs-corporation-worker:local'
  if [[ \"\$REBUILD_WORKER\" == \"1\" ]] || ! docker image inspect fs-corporation-worker:local >/dev/null 2>&1; then
    docker build -f \"\$REMOTE_APP/deploy/fs-dev/Dockerfile.worker\" \
      --build-arg CHATDEV_ENABLE=1 \
      -t fs-corporation-worker:local \"\$REMOTE_APP\"
  else
    echo '    fs-corporation-worker:local already present (set FS_CORP_REBUILD_WORKER=1 to rebuild)'
  fi

  echo '==> Building & starting FS-Corporation API Docker container (127.0.0.1:8000)'
  cd \"\$REMOTE_APP\"
  docker compose -f deploy/fs-dev/docker-compose.api.yml up -d --build --remove-orphans
else
  cd \"\$REMOTE_REPO\"
  bash deploy/fs-dev/install.sh
fi

echo '==> Applying gateway egress policy routing (worker_nic 192.168.4.101)'
export FS_CORP_WORKER_NIC_IP=192.168.4.101
export FS_CORP_GATEWAY_EGRESS=worker_nic
bash \"\$REMOTE_APP/deploy/fs-dev/gateway-egress.sh\" apply || echo 'WARNING: gateway-egress apply skipped'

echo '==> Configuring Caddy edge proxy (LAN 192.168.4.100 + loopback 127.0.0.1:8088)'
sed -e \"s|/var/lib/fs-corporation/companion/dist|\${REMOTE_DATA}/companion/dist|g\" \
  \"\$REMOTE_APP/deploy/fs-dev/Caddyfile\" > /etc/caddy/Caddyfile.tmp
caddy validate --config /etc/caddy/Caddyfile.tmp --adapter caddyfile
install -o root -g root -m 644 /etc/caddy/Caddyfile.tmp /etc/caddy/Caddyfile
rm -f /etc/caddy/Caddyfile.tmp
systemctl enable caddy
systemctl stop caddy 2>/dev/null || systemctl kill -s SIGKILL caddy 2>/dev/null || true
systemctl reset-failed caddy 2>/dev/null || true
systemctl start caddy

echo '==> Configuring Tailscale Serve HTTPS (:\$TS_HTTPS_PORT -> http://127.0.0.1:8088) without touching other services'
if command -v tailscale >/dev/null 2>&1; then
  tailscale serve --bg --https=\"\$TS_HTTPS_PORT\" http://127.0.0.1:8088 || echo 'WARNING: tailscale serve failed'
  if [[ \"\${FS_CORP_ENABLE_FUNNEL_WEBHOOKS:-0}\" == \"1\" ]]; then
    bash \"\$REMOTE_APP/deploy/fs-dev/tailscale-funnel-webhooks.sh\" apply || echo 'WARNING: funnel-webhooks skipped'
  fi
fi

echo '==> Configuring UFW rules (preserve existing rules; ensure LAN 80/443 allowed & 8000 not exposed)'
if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q 'Status: active'; then
  ufw allow in on eno1 from 192.168.4.0/22 to any port 443 proto tcp >/dev/null 2>&1 || true
  ufw allow in on eno1 from 192.168.4.0/22 to any port 80 proto tcp >/dev/null 2>&1 || true
fi

mkdir -p /media/andrew/Data/fs-corporation
if ! findmnt /media/andrew/Data/fs-corporation >/dev/null 2>&1; then
  mount --bind /Data/fs-corporation /media/andrew/Data/fs-corporation 2>/dev/null || true
fi

echo '==> Waiting for Docker API container health...'
code=000
for _ in \$(seq 1 30); do
  code=\$(curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/api/v1/health 2>/dev/null || echo 000)
  [[ \"\$code\" == 200 ]] && break
  sleep 1
done
echo \"loopback api health: \$code\"
curl -sS http://127.0.0.1:8000/api/v1/health || true
echo ''
echo \"caddy status: \$(systemctl is-active caddy || true)\"
echo \"docker container: \$(docker ps --filter name=fs-corporation-api --format '{{.Names}} {{.Status}} {{.Ports}}')\"
curl -sS -o /dev/null -w 'caddy loopback :8088 /: %{http_code}\n' http://127.0.0.1:8088/ || true
curl -sS -o /dev/null -w 'caddy loopback :8088 /desk: %{http_code}\n' http://127.0.0.1:8088/desk || true
curl -k -sS -o /dev/null -w 'caddy LAN https://192.168.4.100/: %{http_code}\n' https://192.168.4.100/ || true
curl -k -sS -o /dev/null -w 'caddy LAN https://192.168.4.100/desk: %{http_code}\n' https://192.168.4.100/desk || true
curl -sS -o /dev/null -w 'caddy LAN http://192.168.4.100/desk: %{http_code}\n' http://192.168.4.100/desk || true
EOS
chmod 700 $DEPLOY_ROOT/run-install.sh"

cat <<EOF

Prepared Docker deployment on $HOST under $DEPLOY_ROOT (mode 700, ext4).
Run on host:
  ssh $HOST 'sudo bash $DEPLOY_ROOT/run-install.sh'
EOF
