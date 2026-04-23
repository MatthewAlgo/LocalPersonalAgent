# AGENTS.md

Conventions, topology, and verification rules for AI coding agents working in this repository.

---

## Repo Layout

```
LocalPersonalAgent/
├── orchestrator/          # FastAPI agent runtime
│   ├── src/
│   │   ├── main.py        # FastAPI app, all routes, lifespan
│   │   ├── agent_service.py   # AgentService.run_chat() — the agent loop
│   │   ├── llm_client.py  # LLMClient — typed, retry-aware Ollama wrapper
│   │   ├── mcp_manager.py # SSESessionManager — MCP connections & catalog
│   │   ├── tool_manager.py    # ToolManager — caching, routing, HTTP fallback
│   │   ├── persistence.py # ChatStore — Postgres thread/message CRUD
│   │   ├── code_execution.py  # E2BCodeExecutor — sandboxed Python via E2B
│   │   ├── config.py      # OrchestratorSettings (pydantic-settings)
│   │   ├── workspace.py   # Workspace path injection for MCP tool args
│   │   ├── utils.py       # extract_json_candidate() — JSON action parser
│   │   ├── queue.py       # Run-queue capacity guard
│   │   ├── run_events.py  # Action-log event coalescing
│   │   └── prompts/
│   │       └── system_prompt.md   # Agent system prompt template
│   └── tests/             # 27 pytest unit + integration tests
│
├── webapp/                # Vite + React operator UI
│   ├── src/
│   │   ├── app/           # AppShell, providers, routing
│   │   ├── features/
│   │   │   ├── chat/      # ChatPanel, useChatState, types
│   │   │   ├── status/    # StatusPanel, useStatusPolling
│   │   │   └── timeline/  # TimelinePanel
│   │   └── shared/
│   │       ├── api/       # chatClient, statusClient, guards, errors
│   │       └── types/     # Shared API shape types
│   └── e2e/               # Playwright E2E tests
│
├── mcp-servers/           # Tool servers (one sub-dir per server)
│   ├── shared/            # MCPServerBase, ToolDescriptor, auth middleware
│   ├── mcp-core/          # list_dir, read_file, write_file, safe_exec
│   ├── mcp-web/           # fetch_url, browser_fetch, surf_web
│   ├── mcp-data/          # list_tables, query_select, redis_get/set
│   └── mcp-git/           # git_status, git_log, git_branch
│
├── scripts/
│   ├── smoke_test.py      # Full-stack smoke test (requires running services)
│   ├── seed-local-env.sh  # One-shot local env bootstrap helper
│   └── check-stack-health.sh  # Health check for all service endpoints
│
├── docs/                  # Planning and design notes
├── docker-compose.yml     # Canonical local runtime definition
├── .env.example           # Source-of-truth for all env vars
├── .env                   # Local overrides (gitignored)
├── README.md              # Full architecture reference
└── AGENTS.md              # This file
```

---

## Service Roles

| Service | Role | Internal Port | Host Port |
|---|---|---|---|
| `orchestrator` | Agent control plane: API, LLM client, MCP sessions, chat persistence | 8000 | 8010 |
| `webapp` | Operator UI: chat, status, timeline | 3000 | 3010 |
| `mcp-core` | Filesystem + guarded shell tools | 8001 | 8001 |
| `mcp-web` | Web fetch + Playwright browser tools | 8002 | 8002 |
| `mcp-data` | Postgres + Redis tools | 8003 | 8003 |
| `mcp-git` | Git inspection tools | 8004 | 8004 |
| `postgres` | Durable chat history | 5432 | — |
| `redis` | Hot conversation ring buffer | 6379 | — |
| `ollama` | Model inference (OpenAI-compatible) | 11434 | 11434 |

---

## Agent Loop (How Tool Calling Works)

Every chat turn follows this exact flow. Know it before touching `agent_service.py` or the system prompt.

```
1. user message arrives at POST /chat
2. thread_id resolved (create or reuse)
3. user message appended to Redis + Postgres
4. tool catalog fetched from ToolManager (may be cached)
5. system prompt rendered with live tool catalog
6. last-10 messages fetched from Redis (Postgres fallback)
7. Pass 1: LLMClient.chat(system + history)
8.   → parse JSON action block via extract_json_candidate()
9.   → if no valid JSON: retry with nudge message
10.  → if action == "final": return reply
11.  → if action == "tool_call": proceed
12. Pass 2 (tool execution):
13.   → asyncio.gather(*[_execute_tool(...) for call in tool_calls])
14.   → each call: ToolManager.call_tool() → MCP SSE → fallback HTTP /invoke
15.   → results appended to Redis + Postgres
16. Pass 3: LLMClient.chat(synthesis prompt + history)
17.   → final reply extracted
18. final reply appended to Redis + Postgres
19. response returned to caller
```

The JSON action format the model must output:

```json
// Tool call
{"action":"tool_call","server":"core","tool":"list_dir","arguments":{"path":"/workspace"}}

// Final answer
{"action":"final","content":"Here is what I found…"}
```

---

## Canonical Verification

Run these before declaring any work done:

```bash
# Python tests (no external services required)
cd orchestrator && pytest

# Frontend unit tests
cd webapp && npm test

# Frontend production build
cd webapp && npm run build

# Quick runtime smoke check (full stack must be running)
curl http://localhost:8010/health
curl -H 'X-API-Key: local-agent-secret' http://localhost:8010/tools

# Full smoke test (validates LLM, MCP, E2B)
python scripts/smoke_test.py --orchestrator-url http://localhost:8010 --api-key local-agent-secret
```

---

## Files You Must Not Edit Casually

These define the service contract. Breaking changes here cascade across multiple services:

| File | Why it's sensitive |
|---|---|
| `docker-compose.yml` | Defines every service name, port, env injection, and dependency ordering |
| `orchestrator/src/config.py` | Every env var alias lives here; a rename breaks all deployments |
| `orchestrator/src/main.py` | API surface, auth middleware, lifespan wiring |
| `webapp/src/shared/api/` | Client-server contract types; guards must match orchestrator response shapes |
| `orchestrator/src/prompts/system_prompt.md` | The system prompt controls the action JSON format the agent loop depends on |
| `.env.example` | Single source of truth for all configurable vars |
| MCP server SSE URLs in compose | Changing these breaks orchestrator ↔ MCP wiring |

Also avoid touching generated artifacts:
- `webapp/playwright-report/`
- `webapp/test-results/`
- `orchestrator/.coverage`, `coverage.xml`

---

## Adding a New MCP Tool

1. Choose the right server (`mcp-core` for filesystem, `mcp-web` for network, etc.).
2. Define a Pydantic input model in that server's `main.py`.
3. Implement the handler function.
4. Register with `server.register_tool(name=..., description=..., input_model=..., handler=...)`.
5. The tool immediately appears in the live catalog (next `ToolManager.get_tools(force_refresh=True)` call).
6. Write a test in the server's `tests/` directory.
7. Update `.env.example` only if the tool needs a new env var.

```python
# Example: adding a new tool to mcp-core
class MyToolInput(BaseModel):
    target: str = Field(default=".")

def my_tool_handler(request: MyToolInput) -> str:
    return f"result for {request.target}"

server.register_tool(
    name="my_tool",
    description="Does something useful in the workspace.",
    input_model=MyToolInput,
    handler=my_tool_handler,
)
```

---

## Adding a New MCP Server

1. Create `mcp-servers/my-server/main.py` — import `MCPServerBase` from `shared`.
2. Create `mcp-servers/my-server/Dockerfile` (copy an existing one).
3. Create `mcp-servers/my-server/requirements.txt`.
4. Add the service to `docker-compose.yml` (follow the pattern of existing MCP services).
5. Add `MCP_MYSERVER_URL` to `.env.example` and `config.py`.
6. Add `"my-server": settings.mcp_myserver_url` to `OrchestratorSettings.mcp_servers()`.
7. The orchestrator will auto-discover all tools via `SSESessionManager.bootstrap_sessions()`.

---

## Changing the Model

The orchestrator uses whichever model is specified in `MODEL_NAME`. Any Ollama model works:

```bash
# Pull a model into the running container
docker exec localpersonalagent-ollama-1 ollama pull llama3:8b

# Update .env
MODEL_NAME=llama3:8b

# Restart the orchestrator
docker compose restart orchestrator
```

The LLMClient tries `MODEL_NAME` first, then each entry in `MODEL_FALLBACK_NAMES`. If all fail with a 5xx, it surfaces a 502 to the caller.

---

## Changing the System Prompt

`orchestrator/src/prompts/system_prompt.md` is the agent's instruction set. The `{{tool_catalog}}` placeholder is replaced at runtime with the live JSON tool catalog.

**Rules that must be preserved** (the agent loop depends on them):
1. Every response must contain exactly one JSON block.
2. The JSON must have an `"action"` key set to either `"tool_call"` or `"final"`.
3. `"tool_call"` responses must include `"server"`, `"tool"`, and `"arguments"` keys.
4. `"final"` responses must include a `"content"` key.

If you change the action format, update `AgentService.run_chat()` and all tests that mock model responses accordingly.

---

## Auth & Tokens

| Token | Used by | Header |
|---|---|---|
| `ORCHESTRATOR_API_KEY` | External callers (webapp, curl) | `X-API-Key` |
| `INTERNAL_SERVICE_TOKEN` | Orchestrator → MCP servers | `Authorization: Bearer <token>` |

The orchestrator generates a random `INTERNAL_SERVICE_TOKEN` at startup if none is provided. For multi-restart consistency, always set it explicitly in `.env`.

---

## Worktrees

Use a dedicated worktree per task to keep the main checkout clean:

```bash
git worktree add .worktrees/<task-name> -b <branch-name>
```

Work in `.worktrees/<task-name>`. The `.worktrees/` directory is gitignored.

---

## MCP Server Auth Middleware

Every MCP server inherits `AuthMiddleware` from `shared/server_base.py`. It checks the `Authorization` header on every HTTP request. If `INTERNAL_SERVICE_TOKEN` is empty, auth is bypassed (development only). In production, always set a strong token.

The middleware runs on the raw ASGI scope *before* the MCP SSE layer, so it covers both SSE connections and the `/tools` + `/invoke` HTTP endpoints.

---

## E2B Code Execution

E2B is enabled when `E2B_API_KEY` is set. The flow:

1. After the assistant generates a reply, `agent_service.py` calls `extract_python_blocks(reply)`.
2. If any ` ```python ``` ` blocks exist, the first one is sent to `E2BCodeExecutor.execute_python()`.
3. The sandbox result (stdout/stderr/ok) is appended to chat history as a `user` message with `tool_payload.server == "e2b"`.
4. This result is visible in the thread message trace and in the webapp's "Tool output" details.

E2B execution is fire-and-add — it does not trigger another LLM pass. The result appears in history for the *next* turn.

---

## Testing Conventions

### Orchestrator Tests

- **No external services** — all tests use mocks. Postgres, Redis, and Ollama are never touched.
- `conftest.py` provides `mock_redis`, `mock_http_client`, `mock_tool_manager`, `MockOllama`, and `orchestrator_client` fixtures.
- The `orchestrator_app` fixture patches the lifespan with a no-op so `TestClient` doesn't try to connect to real services.
- Async tests use `@pytest.mark.anyio`.
- Use `_make_mock_response()` (from `conftest.py`) or `make_mock_response()` (from `tests/support.py`) to build mock HTTP responses — never use raw `MagicMock` for responses that will be `.json()`-called.

### Webapp Tests

- Vitest + `@testing-library/react` for unit/component tests.
- `global.fetch` is mocked in `src/shared/test/setup.ts`.
- Playwright for E2E — requires the full stack running locally.

---

## Common Pitfalls

- **`on_event` is deprecated** — use `@asynccontextmanager lifespan` (already migrated).
- **`max_tokens` too low** — the model needs enough tokens to reason AND output the JSON block. Default is 4096.
- **Empty `INTERNAL_SERVICE_TOKEN`** — the orchestrator auto-generates one per startup if not set, which means MCP servers (which read it at container start) will use a different token. Always set it explicitly.
- **Ollama GPU config on Mac** — the `deploy.resources.reservations` NVIDIA block has been removed. Mac uses CPU/Metal automatically.
- **Tool server names** — the orchestrator normalises server names by stripping the `mcp-` prefix. The model should output `"server":"core"` not `"server":"mcp-core"`. The `ToolManager._normalize_server()` handles both but consistency avoids confusion.
