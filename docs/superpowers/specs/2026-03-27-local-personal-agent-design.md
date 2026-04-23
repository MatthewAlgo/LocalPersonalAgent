# LocalPersonalAgent Design Spec (Draft)

## Summary
Build a local, production-style personal agent that uses Ollama for native model serving and a microservices architecture for the rest of the stack. The system provides a deep agent UI (Command Center + Workflow Canvas), JWT auth, MCP-based tools, and standard infra components (Postgres, Redis, Vector DB, scheduler). All configuration is env-driven with zero hardcoded URLs or secrets.

## Goals
1. Use Ollama’s native local server (configured via `MODEL_API_BASE`, default port 11434) for GPT‑OSS‑20B serving.
2. Microservices architecture for API, orchestrator, MCP servers, and infra.
3. Deep agent UI combining Command Center dashboard + Workflow Canvas.
4. JWT-based auth baked in (login + bearer tokens).
5. MCP tools: file system, web fetch, browser automation, Postgres, Redis, vector store, scheduler, Git.
6. All links, credentials, and service endpoints live in `.env`.
7. Robustness: retries, health checks, strict env validation, observability.

## Non‑Goals
1. Cloud deployment or Kubernetes.
2. Multi‑model scaling beyond a single Ollama server instance.
3. Non-local user management or enterprise SSO.

## Constraints
1. The app does not manage model files; the user installs/loads the model in Ollama.
2. Ollama runs natively on macOS for Metal acceleration.
3. All Ollama access uses `MODEL_API_BASE` (no hardcoded URL).
4. Single-server model (queue and throttling handle load).
5. No hardcoded URLs/keys in code.

## Architecture

### High‑Level Components
- **Native (macOS)**
  - Ollama Local Server (URL via `MODEL_API_BASE`)
- **Docker Microservices**
  - `ui` (Next.js) – Command Center + Workflow Canvas
  - `api` (FastAPI) – JWT auth + user-facing API
  - `orchestrator` (FastAPI worker) – run planning, tool calls, Ollama calls
  - MCP services (separate containers):
    - `mcp-filesystem`
    - `mcp-webfetch`
    - `mcp-browser`
    - `mcp-postgres`
    - `mcp-redis`
    - `mcp-vector`
    - `mcp-scheduler`
    - `mcp-git`
  - Infra:
    - `postgres`
    - `redis`
    - `qdrant`

### Service Responsibilities
- **UI**
  - Auth flow, chat, run history, tool traces
  - Canvas view showing steps, retries, tool invocation graph
- **API**
  - JWT login/refresh
  - User session handling
  - Run submission and status APIs (public entrypoint)
- **Orchestrator (HTTP service + background worker)**
  - HTTP: accepts run jobs from API, exposes internal run status endpoints
  - Worker: consumes Redis Streams queue (consumer groups), executes agent loop
  - Agent loop: prompt → tool selection → tool exec → response
  - Ollama calls via `/api/v1/chat` (base URL from env)
  - Emits run events into Redis streams
  - Persists run metadata to Postgres
- **MCP services**
  - Each tool is isolated and communicates via MCP JSON‑RPC over HTTP/SSE
  - Strict timeouts and structured errors
  - Security boundaries enforced via env (see Security section)
- **Infra**
  - Postgres for persistence
  - Redis for queues/events
  - Qdrant for embeddings/semantic search
  - Scheduler: MCP-backed job enqueuer (separate MCP service)

## Data Flow
1. UI authenticates user with API → receives JWT.
2. UI sends run request → API → Orchestrator.
3. Orchestrator calls Ollama (env `MODEL_API_BASE`).
4. Orchestrator requests tools via MCP services.
5. Tool results are fed back to Ollama.
6. Orchestrator emits event stream to Redis and persists run to Postgres.
7. UI subscribes to run events (SSE) for live updates.

## Environment‑Only Configuration
All services must load config from `.env` files. Any missing env var is a hard failure.

### Required (per service)
**Global**
- `APP_PUBLIC_URL`
- `LOG_LEVEL`

**UI**
- `UI_PORT`
- `API_BASE_URL`

**API**
- `API_PORT`
- `JWT_SECRET`
- `JWT_ACCESS_TTL_MIN`
- `JWT_REFRESH_TTL_DAYS`
- `POSTGRES_URL`
- `REDIS_URL`
- `ORCH_BASE_URL`

**Orchestrator**
- `ORCH_PORT`
- `MODEL_API_BASE`
- `POSTGRES_URL`
- `REDIS_URL`
- `QDRANT_URL`
- `EMBED_BASE_URL`
- `EMBED_MODEL`
- `EMBED_DIM`
- `MCP_FILESYSTEM_URL`
- `MCP_WEBFETCH_URL`
- `MCP_BROWSER_URL`
- `MCP_POSTGRES_URL`
- `MCP_REDIS_URL`
- `MCP_VECTOR_URL`
- `MCP_SCHEDULER_URL`
- `MCP_GIT_URL`

**MCP Tools (required per tool)**
- `FILESYSTEM_ROOT`
- `FILESYSTEM_DENYLIST`
- `WEBFETCH_ALLOWLIST`
- `BROWSER_ALLOWLIST`
- `GIT_SAFE_ROOT`
- `PLAYWRIGHT_ENDPOINT`

## Error Handling & Reliability
- Startup env validation for every service.
- Ollama health checks before runs.
- Tool timeouts and retries with backoff.
- Redis stream recovery for interrupted runs.
- Run queue uses Redis Streams with consumer group ACK + retry on timeout.
- Postgres connection pool + transaction boundaries.
- UI fallback to polling if live updates fail.

## Security Boundaries (MCP)
1. **Filesystem**: confined to `FILESYSTEM_ROOT`, denylist enforced.
2. **Web fetch**: allowlist-only egress by default.
3. **Browser automation**: allowlist-only, no file downloads by default.
4. **Git**: only operates inside `GIT_SAFE_ROOT`.
5. All MCP calls require timeouts and are logged with run IDs.

## Auth Details (JWT)
- Local user model (single-user by default; optional expansion later).
- Passwords stored with bcrypt (configurable cost factor).
- Access tokens short TTL (`JWT_ACCESS_TTL_MIN`), refresh tokens long TTL (`JWT_REFRESH_TTL_DAYS`).
- Refresh tokens stored in Postgres with revocation support.
- Logout revokes refresh token.

## Embeddings Pipeline
- Embedding source: Ollama embeddings endpoint or separate embedding model endpoint.
- Use `EMBED_BASE_URL`, `EMBED_MODEL`, `EMBED_DIM`. When using Ollama, embeddings path is `/api/v1/embeddings`.
- Qdrant collection metric: cosine (default).

## Live Updates
- Orchestrator emits run events to Redis Streams.
- API owns the SSE endpoint and fanout to UI.
- UI reconnects using last event ID to resume streams.

## Testing Plan
- MCP contract tests: tools/list + sample invocation.
- Integration tests: API → Orchestrator → Ollama.
- UI smoke tests: login, run creation, run observation.
- Failure tests: Ollama down, Redis down, tool timeout.
- Live update test: SSE reconnect using last event ID.
- Load sanity: bounded concurrent runs under single‑server constraints.

## Deployment (Local)
1. Start Ollama server natively on macOS.
2. Run `docker compose up -d` for microservices + infra.
3. For containers, set `MODEL_API_BASE` to `http://host.docker.internal:11434` (or your custom port).
4. Access UI via `APP_PUBLIC_URL`.

## Open Questions
- Exact Ollama API endpoints in use (confirm `/api/v1/chat` and `/api/v1/embeddings`).
- Whether UI should include multi-run batch queues or only sequential runs.
