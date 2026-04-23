#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

copy_if_missing() {
  local src="$1"
  local dst="$2"
  if [[ -f "$src" && ! -f "$dst" ]]; then
    cp "$src" "$dst"
  fi
}

copy_if_missing "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
copy_if_missing "$ROOT_DIR/orchestrator/.env.example" "$ROOT_DIR/orchestrator/.env"
copy_if_missing "$ROOT_DIR/webapp/.env.example" "$ROOT_DIR/webapp/.env"

if [[ ! -f "$ROOT_DIR/.env" ]]; then
  echo "Missing required root .env file and no .env.example found to copy" >&2
  exit 1
fi

ROOT_ENV_PATH="$ROOT_DIR/.env"
python3 - "$ROOT_ENV_PATH" <<'PY'
from pathlib import Path
import sys

env_path = Path(sys.argv[1])
raw = env_path.read_text(encoding="utf-8")
lines = [line.rstrip("\n") for line in raw.splitlines()]

defaults = {
    "MODEL_API_BASE": "http://ollama:11434/v1",
    "MODEL_NAME": "gemma4:e2b",
    "MODEL_FALLBACK_NAMES": "gemma2,gemma:2b",
    "MODEL_REQUEST_MAX_RETRIES": "2",
    "MODEL_REQUEST_RETRY_BASE_MS": "300",
    "ALLOWED_ORIGINS": "http://localhost:3010",
    "ORCHESTRATOR_PORT": "8010",
    "WEB_PORT": "3010",
    "OLLAMA_PORT": "11434",
    "ORCHESTRATOR_API_KEY": "local-agent-secret",
    "INTERNAL_SERVICE_TOKEN": "dev-internal-token-456",
    "E2B_API_KEY": "",
    "E2B_TIMEOUT_SECONDS": "60",
}

found = {}
for idx, line in enumerate(lines):
    if not line or line.lstrip().startswith("#") or "=" not in line:
        continue
    key, _ = line.split("=", 1)
    key = key.strip()
    if key in defaults:
        found[key] = idx

for key, value in defaults.items():
    new_line = f"{key}={value}"
    if key in found:
        lines[found[key]] = new_line
    else:
        lines.append(new_line)

env_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
PY

cat > "$ROOT_DIR/orchestrator/.env" <<'EOF'
MODEL_API_BASE=http://ollama:11434/v1
MODEL_NAME=gemma4:e2b
MODEL_FALLBACK_NAMES=gemma2,gemma:2b
MODEL_REQUEST_MAX_RETRIES=2
MODEL_REQUEST_RETRY_BASE_MS=300
E2B_API_KEY=
E2B_TIMEOUT_SECONDS=60
ORCHESTRATOR_API_KEY=local-agent-secret
INTERNAL_SERVICE_TOKEN=dev-internal-token-456
ALLOWED_ORIGINS=http://localhost:3010
REDIS_URL=redis://localhost:6379
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/mcp_agents
MCP_CORE_URL=http://localhost:8001/sse
MCP_WEB_URL=http://localhost:8002/sse
MCP_DATA_URL=http://localhost:8003/sse
MCP_GIT_URL=http://localhost:8004/sse
EOF

cat > "$ROOT_DIR/webapp/.env" <<'EOF'
VITE_PROXY_TARGET=http://localhost:8010
VITE_ORCHESTRATOR_API_KEY=local-agent-secret
EOF

echo "Seeded local .env files:"
echo " - $ROOT_DIR/.env"
echo " - $ROOT_DIR/orchestrator/.env"
echo " - $ROOT_DIR/webapp/.env"
