#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

ORCH_URL="${ORCH_URL:-http://localhost:8010/health}"
WEB_URL="${WEB_URL:-http://localhost:3010}"
MCP_CORE_SSE_URL="${MCP_CORE_SSE_URL:-http://localhost:8001/sse}"
MCP_WEB_SSE_URL="${MCP_WEB_SSE_URL:-http://localhost:8002/sse}"
MCP_DATA_SSE_URL="${MCP_DATA_SSE_URL:-http://localhost:8003/sse}"
MCP_GIT_SSE_URL="${MCP_GIT_SSE_URL:-http://localhost:8004/sse}"
INTERNAL_SERVICE_TOKEN="${INTERNAL_SERVICE_TOKEN:-dev-internal-token-456}"

TIMEOUT_SECONDS="${TIMEOUT_SECONDS:-120}"
START_TS="$(date +%s)"

wait_for_url() {
  local name="$1"
  local url="$2"

  while true; do
    if curl -fsS "$url" >/dev/null 2>&1; then
      echo "[ok] $name is reachable at $url"
      return 0
    fi

    local now
    now="$(date +%s)"
    if (( now - START_TS > TIMEOUT_SECONDS )); then
      echo "[error] timeout waiting for $name at $url" >&2
      return 1
    fi
    sleep 2
  done
}

check_sse() {
  local name="$1"
  local url="$2"
  local headers
  headers="$(curl -sS -D - -o /dev/null -N --max-time 5 -H "Authorization: Bearer $INTERNAL_SERVICE_TOKEN" "$url" || true)"

  if echo "$headers" | grep -qi "content-type: text/event-stream"; then
    echo "[ok] $name SSE endpoint returned text/event-stream"
  else
    echo "[warn] $name SSE endpoint did not expose text/event-stream. Raw headers:" >&2
    echo "$headers" >&2
    return 1
  fi
}

echo "Checking orchestrator and webapp HTTP health"
wait_for_url "orchestrator" "$ORCH_URL"
wait_for_url "webapp" "$WEB_URL"

echo "Checking MCP SSE endpoints"
check_sse "mcp-core" "$MCP_CORE_SSE_URL"
check_sse "mcp-web" "$MCP_WEB_SSE_URL"
check_sse "mcp-data" "$MCP_DATA_SSE_URL"
check_sse "mcp-git" "$MCP_GIT_SSE_URL"

echo "All core endpoints passed health checks"
