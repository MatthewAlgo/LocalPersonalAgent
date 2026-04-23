# CLAUDE.md

## Runtime model

This repo runs locally with Docker Compose, but the model endpoint stays on the host.

- Docker Compose starts the orchestrator, webapp, Postgres, Redis, and MCP servers.
- Ollama runs natively on macOS and serves the model API at `http://host.docker.internal:11434/v1`.
- The orchestrator reaches Ollama through `host.docker.internal`, not through a containerized model service.

## Required services

Minimum local stack:

- Ollama with a loaded model
- Docker Desktop
- orchestrator
- webapp
- Postgres
- Redis
- `mcp-core`
- `mcp-web`
- `mcp-data`
- `mcp-git`

Important env vars:

| Variable | Purpose |
| --- | --- |
| `MODEL_API_BASE` | Ollama API base URL |
| `MODEL_NAME` | Model identifier used by the orchestrator |
| `ORCHESTRATOR_API_KEY` | Public API key for the orchestrator |
| `INTERNAL_SERVICE_TOKEN` | Shared token for internal service-to-service calls |
| `ALLOWED_ORIGINS` | Browser origin allowlist for the API |
| `REDIS_URL` | Redis connection string |
| `DATABASE_URL` | Postgres connection string |
| `MCP_CORE_URL` | Core MCP SSE endpoint |
| `MCP_WEB_URL` | Web MCP SSE endpoint |
| `MCP_DATA_URL` | Data MCP SSE endpoint |
| `MCP_GIT_URL` | Git MCP SSE endpoint |

Use `.env.example` as the source of truth for local values.

## Security assumptions

- This is a local-first stack, not a public cloud deployment.
- Secrets stay in local `.env` files and must not be committed.
- The default compose values are development-only and should not be reused for production.
- The orchestrator validates `X-API-Key`; internal service calls use `INTERNAL_SERVICE_TOKEN`.
- The webapp only needs browser access to the orchestrator, so keep `ALLOWED_ORIGINS` narrow when not testing locally.

## Cloud and CI implications

- There is no first-class cloud deployment target in this repo today.
- Any cloud or CI runtime would need its own model endpoint, since Ollama is assumed to live on the host.
- The compose file is the canonical local integration contract, so CI should mirror its env vars and service topology as closely as possible.
- If you add hosted deployment later, document the model endpoint, token handling, and storage assumptions separately from the local stack.
