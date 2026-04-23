# LocalPersonalAgent

A fully self-hostable, locally-running AI agent stack. It combines **Ollama** (for model inference), **MCP servers** (for tool execution), **FastAPI** (for the agent runtime), and a **Vite + React** UI into a single Docker Compose deployment.

The agent reasons over a conversation, decides which tools to call, executes them via MCP, and synthesises a final answer — all running on your own hardware with no data leaving your machine.

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Request Lifecycle](#request-lifecycle)
3. [Service Inventory](#service-inventory)
4. [MCP Tool Catalog](#mcp-tool-catalog)
5. [Agent Loop](#agent-loop)
6. [Persistence & State](#persistence--state)
7. [Security Model](#security-model)
8. [Prerequisites](#prerequisites)
9. [Quick Start](#quick-start)
10. [Configuration Reference](#configuration-reference)
11. [Running Tests](#running-tests)
12. [Smoke Testing](#smoke-testing)
13. [Notes & Limitations](#notes--limitations)

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Docker Compose Network                        │
│                                                                     │
│  ┌──────────┐   HTTP /api/*   ┌────────────────────────────────┐   │
│  │  webapp  │ ──────────────► │         orchestrator           │   │
│  │ (React)  │ ◄────────────── │  (FastAPI agent runtime)       │   │
│  │ :3010    │  JSON response  │         :8000 (internal)       │   │
│  └──────────┘                 │         :8010 (host)           │   │
│                               └────┬──────────────┬────────────┘   │
│                                    │              │                 │
│              MCP SSE sessions       │              │ Chat history    │
│         ┌──────────────────────────┘              │                 │
│         │                                         │                 │
│   ┌─────▼──────┐  ┌──────────┐  ┌─────────┐    ┌▼──────────────┐ │
│   │  mcp-core  │  │  mcp-web │  │ mcp-git │    │   postgres    │ │
│   │  :8001     │  │  :8002   │  │  :8004  │    │   :5432       │ │
│   └────────────┘  └──────────┘  └─────────┘    └───────────────┘ │
│                                                                     │
│   ┌────────────┐                                ┌───────────────┐  │
│   │  mcp-data  │                                │     redis     │  │
│   │  :8003     │                                │   :6379       │  │
│   └────────────┘                                └───────────────┘  │
│                                                                     │
│   ┌────────────────────────────────────────────────────────────┐   │
│   │                    ollama  :11434                          │   │
│   │          (model: gemma4:e2b or any Ollama model)           │   │
│   └────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

### Key Design Decisions

| Decision | Rationale |
|---|---|
| Ollama inside Docker | Keeps the full stack containerised on any platform (CPU/Metal/NVIDIA) |
| MCP over SSE | Standard model-context-protocol; each tool server is independently restartable |
| OpenAI-compatible API | Any model served by Ollama (or vLLM, LM Studio, etc.) works without code changes |
| Redis for hot history | Low-latency last-N message window; Postgres as cold durable store |
| E2B for sandboxed execution | Python code blocks in model responses are executed in an isolated cloud sandbox |

---

## Request Lifecycle

```
User types prompt in webapp
        │
        ▼
POST /api/chat  (proxied by Vite dev server to orchestrator)
        │
        ▼
orchestrator receives ChatRequest
 ├─ resolves / creates thread_id (Postgres)
 ├─ appends user message to Redis + Postgres
 ├─ fetches last-10 messages as context window
 ├─ builds system prompt (injects live tool catalog)
 │
 ▼
LLMClient.chat()  →  POST /v1/chat/completions  →  Ollama (gemma4:e2b)
        │
        ▼
Model returns text  (may contain JSON action block)
        │
  extract_json_candidate() parses action block
        │
        ├─── action == "final"  ──────────────────────────────────────────────┐
        │                                                                      │
        └─── action == "tool_call"                                            │
                │                                                             │
                ▼                                                             │
  asyncio.gather() → ToolManager.call_tool() per tool                        │
     │                                                                        │
     ├─ tries SSE ClientSession  (MCP protocol)                              │
     └─ falls back to HTTP /invoke  (direct JSON REST)                       │
                │                                                             │
                ▼                                                             │
  tool results appended to history  (Redis + Postgres)                       │
                │                                                             │
                ▼                                                             │
  Second LLM call: synthesise final answer from tool results                 │
                │                                                             │
                └─────────────────────────────────────────────────────────┐  │
                                                                          │  │
                                                                          ▼  ▼
                                           assistant message saved  →  JSON response
                                              to Redis + Postgres      returned to UI
```

---

## Service Inventory

### `orchestrator` — Agent Runtime (FastAPI)

The control plane. Responsible for:

- **API surface** (`/health`, `/chat`, `/tools`, `/threads`, `/live`)
- **Authentication** via `X-API-Key` header (all endpoints except `/health`)
- **LLM communication** — wraps Ollama's OpenAI-compatible chat completions endpoint with retry/fallback logic
- **Tool orchestration** — parallel async `asyncio.gather()` across any number of tool calls per turn
- **MCP session management** — persistent SSE connections to each MCP server with automatic reconnect and heartbeat
- **Chat persistence** — a Redis ring buffer (hot, 7-day TTL) backed by Postgres (cold, configurable retention)
- **E2B integration** — detects Python code blocks in model responses and executes them in a sandboxed E2B environment

Key source files:

| File | Purpose |
|---|---|
| `src/main.py` | FastAPI app, all routes, lifespan startup/shutdown |
| `src/agent_service.py` | `AgentService.run_chat()` — the full agent loop |
| `src/llm_client.py` | Typed LLM client (retries, fallback models, error classification) |
| `src/mcp_manager.py` | `SSESessionManager` — MCP SSE connections, heartbeats, tool catalog |
| `src/tool_manager.py` | `ToolManager` — tool caching, call routing, HTTP fallback |
| `src/persistence.py` | `ChatStore` — Postgres thread/message CRUD |
| `src/code_execution.py` | `E2BCodeExecutor` — sandboxed Python execution |
| `src/config.py` | `OrchestratorSettings` (pydantic-settings, env-driven) |
| `src/prompts/system_prompt.md` | Agent system prompt template |
| `src/workspace.py` | Workspace path injection heuristics |
| `src/utils.py` | `extract_json_candidate()` — robust JSON action parser |

### `webapp` — Operator UI (Vite + React)

The operator dashboard. Responsible for:

- **Chat timeline** — renders conversation history with markdown, tool trace collapsible, and re-hydrates from Postgres on load
- **Status panel** — polls `/health` to show model readiness, E2B status, and tool count
- **Timeline panel** — displays action log entries from agent turns
- Dev proxy: Vite rewrites `/api/*` → orchestrator, so no CORS issues in development

Key source layout:

```
webapp/src/
├── app/          AppShell, routing
├── features/
│   ├── chat/     ChatPanel, useChatState (Zustand), types
│   ├── status/   StatusPanel, useStatusPolling
│   └── timeline/ TimelinePanel
├── shared/
│   ├── api/      chatClient, statusClient, guards, error types
│   └── types/    API shape types
└── index.css     Design system (tokens, components, layout)
```

### `mcp-core` — Filesystem + Shell Tools (:8001)

| Tool | Arguments | Description |
|---|---|---|
| `list_dir` | `path` | List directory entries under workspace root |
| `read_file` | `path` | Read a UTF-8 file |
| `write_file` | `path`, `content` | Write UTF-8 content to a file |
| `safe_exec` | `command` | Run an allowlisted command (`ls`, `pwd`, `pytest`, `git status/log`) |

All paths are confined to `WORKSPACE_ROOT` via `confine_to_root()`. Shell execution is restricted to an allowlist.

### `mcp-web` — Web Access Tools (:8002)

| Tool | Arguments | Description |
|---|---|---|
| `fetch_url` | `url` | HTTP fetch, returns cleaned text |
| `browser_fetch` | `url` | Playwright-rendered fetch (JS-heavy pages) |
| `surf_web` | `url` | Fast HTTP first, Playwright fallback |

Respects `WEB_ALLOWLIST` env var (glob patterns). Playwright is pre-installed in the container.

### `mcp-data` — Database Tools (:8003)

| Tool | Arguments | Description |
|---|---|---|
| `list_tables` | — | List public Postgres tables |
| `query_select` | `sql` | Read-only SELECT query |
| `redis_get` | `key` | Get a Redis key |
| `redis_set` | `key`, `value`, `ttl_seconds` | Set a Redis key with TTL |

Connects to the same Postgres/Redis instances used by the orchestrator.

### `mcp-git` — Git Tools (:8004)

| Tool | Arguments | Description |
|---|---|---|
| `git_status` | `repo_path` | Show working tree status |
| `git_log` | `limit`, `repo_path` | Show recent commits |
| `git_branch` | `repo_path` | List branches |

Paths are confined to `GIT_SAFE_ROOT`.

### `postgres` — Durable Store

`pgvector/pgvector:pg16`. Stores:
- `chat_threads` — one row per conversation thread
- `chat_messages` — all messages with role, content, tool payloads, and timestamps

Schema is initialised at orchestrator startup via `ChatStore.init_schema()`.

### `redis` — Hot Cache / Queue

`redis:7-alpine` with append-only persistence. Stores:
- `chat_history:{user_id}:{thread_id}` — last-N messages as a capped list (7-day TTL)

### `ollama` — Model Server (:11434)

`ollama/ollama:latest`. Serves models via an OpenAI-compatible `/v1/chat/completions` endpoint. The default model is `gemma4:e2b`. Pull any model with `docker exec localpersonalagent-ollama-1 ollama pull <model>`.

---

## Agent Loop

The `AgentService.run_chat()` method implements a two-pass loop:

```
Pass 1: Reasoning + Action Selection
  └─ System prompt (with tool catalog) + conversation window → LLM
  └─ Parse JSON action block from response
     ├─ No valid JSON → retry with explicit nudge
     ├─ action == "final" → return reply directly
     └─ action == "tool_call" → gather tool results (Pass 2)

Pass 2: Tool Execution + Synthesis  (only if tool_call was returned)
  └─ Execute all tool_calls in parallel via asyncio.gather()
  └─ Append tool inputs + outputs to conversation history
  └─ System prompt (synthesis) + history window → LLM (second call)
  └─ Return final synthesised reply
```

E2B code execution is an orthogonal path: if the assistant's reply contains a ` ```python ``` ` block and `E2B_API_KEY` is set, the code is executed in a sandbox and the result is appended to history before the response is returned.

---

## Persistence & State

```
Incoming message
      │
      ├──► Redis RPUSH  chat_history:{user_id}:{thread_id}  (hot, 7-day TTL)
      └──► Postgres INSERT chat_messages  (cold, retention_days configurable)

History retrieval (per turn)
      │
      ├── Redis LRANGE  (last 10 messages, fast)
      └── Postgres fallback  (if Redis miss — e.g. after restart)
             └── backfills Redis on hit
```

Thread IDs are resolved by `ChatStore.resolve_thread_id()`:
- If the client passes an existing `thread_id` → use it (after ownership check)
- If empty → create a new thread and return the new ID
- This means the first message in a session always auto-creates a thread

---

## Security Model

| Layer | Mechanism |
|---|---|
| Public API | `X-API-Key` header (`ORCHESTRATOR_API_KEY`). All `/chat`, `/tools`, `/threads` endpoints require it. |
| Internal service calls | `INTERNAL_SERVICE_TOKEN` bearer token. MCP servers validate this on every request. |
| User isolation | Per-user namespacing: `chat_history:{HMAC(api_key, salt)}:{thread_id}` in Redis; thread ownership enforced in Postgres. |
| Filesystem | `confine_to_root()` prevents path traversal. All file/git operations are restricted to declared workspace root. |
| Shell execution | `safe_exec` allowlist; `shell=False`; 30-second timeout. |
| Web access | `WEB_ALLOWLIST` glob controls what URLs MCP-web can fetch. |
| Secrets | Never hardcoded. Runtime values come from `.env` (excluded from git via `.gitignore`). |

> **This stack is designed for local use only.** The default dev credentials (`local-agent-secret`, `dev-internal-token-456`) are intentionally simple. If you expose this stack to a network, generate strong random tokens.

---

## Prerequisites

- **Docker Desktop** (Mac/Windows/Linux)
- An Ollama-compatible model pulled into the container (see Quick Start)
- *(Optional)* An [E2B](https://e2b.dev/) API key for sandboxed Python execution

---

## Quick Start

```bash
# 1. Clone and enter the repo
git clone <your-repo-url>
cd LocalPersonalAgent

# 2. Create your local env file
cp .env.example .env
# Edit .env if needed — the defaults work out of the box for local dev

# 3. Build and start all services
docker compose build
docker compose up -d

# 4. Pull the default model into the running Ollama container
docker exec localpersonalagent-ollama-1 ollama pull gemma4:e2b

# 5. Verify the stack is healthy
curl http://localhost:8010/health

# 6. Open the UI
open http://localhost:3010
```

The UI will be at `http://localhost:3010`. Set the **Workspace Path** to `/workspace` (or any subdirectory of the mounted project) and start chatting.

### Using a Different Model

```bash
# Pull any Ollama model
docker exec localpersonalagent-ollama-1 ollama pull llama3:8b

# Update .env
MODEL_NAME=llama3:8b

# Restart the orchestrator to pick up the new config
docker compose restart orchestrator
```

---

## Configuration Reference

All values are set in `.env` (copy from `.env.example`). Docker Compose injects them into each service.

| Variable | Default | Description |
|---|---|---|
| `ORCHESTRATOR_API_KEY` | `local-agent-secret` | Public API key for all orchestrator endpoints |
| `INTERNAL_SERVICE_TOKEN` | `dev-internal-token-456` | Shared token for orchestrator ↔ MCP auth |
| `MODEL_API_BASE` | `http://ollama:11434/v1` | OpenAI-compatible base URL for model inference |
| `MODEL_NAME` | `gemma4:e2b` | Primary model identifier |
| `MODEL_FALLBACK_NAMES` | `gemma2,gemma:2b` | Comma-separated fallbacks if primary is unavailable |
| `MODEL_REQUEST_MAX_RETRIES` | `2` | Number of retries on 5xx model errors |
| `MODEL_REQUEST_RETRY_BASE_MS` | `300` | Base backoff in milliseconds (exponential) |
| `E2B_API_KEY` | *(empty)* | E2B API key — enables sandboxed Python execution |
| `E2B_TIMEOUT_SECONDS` | `60` | Max execution time per E2B sandbox run |
| `ALLOWED_ORIGINS` | `http://localhost:3010` | Browser origin allowlist (CORS) |
| `ORCHESTRATOR_PORT` | `8010` | Host port for the orchestrator |
| `WEB_PORT` | `3010` | Host port for the webapp |
| `OLLAMA_PORT` | `11434` | Host port for Ollama |
| `REDIS_URL` | `redis://redis:6379` | Redis connection string |
| `DATABASE_URL` | `postgresql://postgres:postgres@postgres:5432/mcp_agents` | Postgres connection string |
| `MCP_CORE_URL` | `http://mcp-core:8001/sse` | mcp-core SSE endpoint |
| `MCP_WEB_URL` | `http://mcp-web:8002/sse` | mcp-web SSE endpoint |
| `MCP_DATA_URL` | `http://mcp-data:8003/sse` | mcp-data SSE endpoint |
| `MCP_GIT_URL` | `http://mcp-git:8004/sse` | mcp-git SSE endpoint |
| `WORKSPACE_ROOT_HOST` | `./` | Host directory mounted as `/workspace` in containers |
| `CHAT_RETENTION_DAYS` | `90` | Days to retain chat history in Postgres |

---

## Running Tests

### Orchestrator (Python)

```bash
cd orchestrator
# activate your venv if needed
pytest
```

All 27 tests run without any external services (Postgres, Redis, Ollama) — they use in-memory mocks.

### Webapp (TypeScript)

```bash
cd webapp
npm test        # vitest unit tests (24 tests)
npm run build   # production build sanity check
```

### E2E (Playwright)

```bash
cd webapp
npm run test:e2e   # requires the full stack running at localhost:3010
```

---

## Smoke Testing

With the full stack running and a model loaded:

```bash
python scripts/smoke_test.py \
  --orchestrator-url http://localhost:8010 \
  --api-key local-agent-secret \
  --workspace-path /workspace
```

The smoke test validates:
1. `/health` is reachable and the model is `ready`
2. `/live` SSE stream emits events
3. Basic LLM generation succeeds (non-empty reply)
4. E2B Python execution path (requires `E2B_API_KEY` to be set)
5. MCP git routing (verifies `git_branch` tool was invoked)

---

## Notes & Limitations

- **Local-first by design.** There is no cloud deployment target. Any cloud runtime would need its own model endpoint and secret management.
- **E2B is optional.** If `E2B_API_KEY` is not set, code blocks in model responses are silently skipped — the agent still works, just without sandboxed Python execution.
- **Model quality matters.** The agent loop depends on the model reliably producing a JSON action block. Smaller or heavily quantised models may hallucinate or omit the required JSON, causing the agent to fall back to a plain text reply. The system prompt includes explicit examples and rules to mitigate this.
- **MCP tool auth.** Every MCP server validates the `Authorization: Bearer <INTERNAL_SERVICE_TOKEN>` header. If the token is empty, auth is skipped (only acceptable in a fully trusted local network).
- **Ollama on Apple Silicon.** Ollama runs natively via Metal acceleration inside the container on Apple Silicon Macs. No special configuration is needed.
