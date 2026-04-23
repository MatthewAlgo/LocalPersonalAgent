import logging
import os
import secrets
import asyncio
import json
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any

import httpx
import redis
from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security.api_key import APIKeyHeader
from pydantic import BaseModel, Field
from starlette.responses import StreamingResponse

from src.agent_service import AgentService
from src.code_execution import E2BCodeExecutor
from src.config import OrchestratorSettings, load_settings
from src.mcp_manager import SSESessionManager
from src.persistence import ChatStore, create_chat_store
from src.tool_manager import ToolManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class _RuntimeFallbackSettings:
    model_api_base = "http://host.docker.internal:11434/v1"
    model_name = "gemma4:e2b"
    model_fallback_names = ["gemma2", "gemma:2b"]
    orchestrator_api_key = "dev-key-123"
    redis_url = "redis://redis:6379/0"
    database_url = ""
    allowed_origins = ["*"]
    internal_service_token = ""
    chat_retention_days = 90
    user_id_salt = ""
    model_request_max_retries = 2
    model_request_retry_base_ms = 300
    e2b_api_key = ""
    e2b_timeout_seconds = 60
    mcp_core_url = "http://mcp-core:8001/sse"
    mcp_web_url = "http://mcp-web:8002/sse"
    mcp_data_url = "http://mcp-data:8003/sse"
    mcp_git_url = "http://mcp-git:8004/sse"

    def mcp_servers(self) -> dict[str, str]:
        return {
            "core": self.mcp_core_url,
            "web": self.mcp_web_url,
            "data": self.mcp_data_url,
            "git": self.mcp_git_url,
        }


def _load_runtime_settings() -> OrchestratorSettings | _RuntimeFallbackSettings:
    try:
        return load_settings()
    except Exception as exc:
        logger.warning("Falling back to default runtime settings: %s", exc)
        fallback = _RuntimeFallbackSettings()
        fallback.model_api_base = os.getenv("MODEL_API_BASE", fallback.model_api_base)
        fallback.model_name = os.getenv("MODEL_NAME", fallback.model_name)
        fallback.model_fallback_names = [
            item.strip() for item in os.getenv("MODEL_FALLBACK_NAMES", ",".join(fallback.model_fallback_names)).split(",") if item.strip()
        ]
        fallback.orchestrator_api_key = os.getenv("ORCHESTRATOR_API_KEY", fallback.orchestrator_api_key)
        fallback.redis_url = os.getenv("REDIS_URL", fallback.redis_url)
        fallback.database_url = os.getenv("DATABASE_URL", fallback.database_url)
        fallback.allowed_origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")
        fallback.internal_service_token = os.getenv("INTERNAL_SERVICE_TOKEN", fallback.internal_service_token)
        fallback.user_id_salt = os.getenv("USER_ID_SALT", fallback.user_id_salt)
        fallback.chat_retention_days = int(os.getenv("CHAT_RETENTION_DAYS", str(fallback.chat_retention_days)))
        fallback.model_request_max_retries = int(
            os.getenv("MODEL_REQUEST_MAX_RETRIES", str(fallback.model_request_max_retries))
        )
        fallback.model_request_retry_base_ms = int(
            os.getenv("MODEL_REQUEST_RETRY_BASE_MS", str(fallback.model_request_retry_base_ms))
        )
        fallback.e2b_api_key = os.getenv("E2B_API_KEY", fallback.e2b_api_key)
        fallback.e2b_timeout_seconds = int(os.getenv("E2B_TIMEOUT_SECONDS", str(fallback.e2b_timeout_seconds)))
        fallback.mcp_core_url = os.getenv("MCP_CORE_URL", fallback.mcp_core_url)
        fallback.mcp_web_url = os.getenv("MCP_WEB_URL", fallback.mcp_web_url)
        fallback.mcp_data_url = os.getenv("MCP_DATA_URL", fallback.mcp_data_url)
        fallback.mcp_git_url = os.getenv("MCP_GIT_URL", fallback.mcp_git_url)
        return fallback


settings = _load_runtime_settings()
internal_service_token = settings.internal_service_token
if not internal_service_token:
    internal_service_token = secrets.token_urlsafe(32)
    logger.info("INTERNAL_SERVICE_TOKEN not provided. Generated secure default token.")

user_id_salt = settings.user_id_salt or internal_service_token

@asynccontextmanager
async def lifespan(application: FastAPI):
    # ---- startup ----
    limits = httpx.Limits(max_keepalive_connections=20, max_connections=50)
    application.state.http_client = httpx.AsyncClient(limits=limits, timeout=90.0)

    if chat_store:
        chat_store.init_schema()

    await mcp_manager.bootstrap_sessions()
    await tool_manager.get_tools(force_refresh=True)

    application.state.model_status = await validate_model_connectivity(application.state.http_client)
    if chat_store:
        deleted = chat_store.cleanup_expired()
        if deleted:
            logger.info("Removed expired threads during startup count=%s", deleted)

    yield

    # ---- shutdown ----
    await mcp_manager.close_all()
    if hasattr(application.state, "http_client"):
        await application.state.http_client.aclose()


app = FastAPI(title="LocalPersonalAgent Orchestrator", version="1.1.0", lifespan=lifespan)
redis_client = redis.from_url(settings.redis_url, decode_responses=True)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

mcp_manager = SSESessionManager(settings.mcp_servers(), internal_service_token)
tool_manager = ToolManager(mcp_manager)
chat_store: ChatStore | None = create_chat_store(settings.database_url, settings.chat_retention_days)
code_executor = E2BCodeExecutor(api_key=settings.e2b_api_key, timeout_seconds=settings.e2b_timeout_seconds)


async def verify_api_key(api_key: str = Security(api_key_header)) -> str:
    if not api_key or api_key != settings.orchestrator_api_key:
        raise HTTPException(status_code=403, detail="Invalid or missing X-API-Key")
    return api_key


class ToolInvokeRequest(BaseModel):
    server: str = Field(..., description="MCP server name")
    tool: str = Field(..., description="Tool name")
    arguments: dict[str, Any] = Field(default_factory=dict)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    thread_id: str = Field(default="")
    allow_tools: bool = Field(default=True)
    workspace_path: str = Field(default="/workspace")


class ThreadCreateRequest(BaseModel):
    workspace_path: str = Field(default="/workspace")


@app.get("/tools", dependencies=[Depends(verify_api_key)])
async def tools() -> dict[str, Any]:
    catalog = await tool_manager.get_tools()
    return {"ok": True, "tools": catalog}


@app.get("/health")
async def health() -> dict[str, Any]:
    model_status = getattr(app.state, "model_status", {"ready": False, "detail": "startup pending"})
    return {
        "ok": True,
        "service": "orchestrator",
        "model_endpoint": settings.model_api_base,
        "model_name": settings.model_name,
        "fallback_models": settings.model_fallback_names,
        "e2b_enabled": code_executor.enabled,
        "model_status": model_status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/chat")
async def chat(request: ChatRequest, api_key: str = Depends(verify_api_key)) -> dict[str, Any]:
    user_id = derive_user_id(api_key)
    agent = AgentService(
        redis_client=redis_client,
        http_client=app.state.http_client,
        tool_manager=tool_manager,
        model_api_base=settings.model_api_base,
        model_name=settings.model_name,
        chat_store=chat_store,
        user_id=user_id,
        max_model_retries=settings.model_request_max_retries,
        retry_base_ms=settings.model_request_retry_base_ms,
        fallback_model_names=settings.model_fallback_names,
        code_executor=code_executor,
    )
    return await agent.run_chat(
        request.message,
        request.thread_id,
        request.allow_tools,
        request.workspace_path,
    )


@app.get("/threads")
async def list_threads(api_key: str = Depends(verify_api_key)) -> dict[str, Any]:
    user_id = derive_user_id(api_key)
    if not chat_store:
        return {"ok": True, "threads": []}

    try:
        threads = chat_store.list_threads(user_id)
    except Exception as exc:
        logger.warning("Unable to list threads: %s", exc)
        return {"ok": True, "threads": []}
    return {
        "ok": True,
        "threads": [
            {
                "thread_id": thread.thread_id,
                "workspace_path": thread.workspace_path,
                "created_at": thread.created_at,
                "updated_at": thread.updated_at,
                "last_message_at": thread.last_message_at,
            }
            for thread in threads
        ],
    }


@app.post("/threads")
async def create_thread(request: ThreadCreateRequest, api_key: str = Depends(verify_api_key)) -> dict[str, Any]:
    user_id = derive_user_id(api_key)
    if not chat_store:
        raise HTTPException(status_code=503, detail="Persistent storage is not configured")

    try:
        thread_id = chat_store.create_thread(user_id=user_id, workspace_path=request.workspace_path)
    except Exception as exc:
        logger.warning("Unable to create thread: %s", exc)
        raise HTTPException(status_code=503, detail="Persistent storage is unavailable") from exc
    return {"ok": True, "thread_id": thread_id}


@app.get("/threads/{thread_id}/messages")
async def get_thread_messages(thread_id: str, api_key: str = Depends(verify_api_key)) -> dict[str, Any]:
    user_id = derive_user_id(api_key)
    if not chat_store:
        return {"ok": True, "thread_id": thread_id, "messages": []}

    try:
        records = chat_store.get_thread_messages(user_id=user_id, thread_id=thread_id)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except Exception as exc:
        logger.warning("Unable to read thread messages: %s", exc)
        return {"ok": True, "thread_id": thread_id, "messages": []}

    return {
        "ok": True,
        "thread_id": thread_id,
        "messages": [
            {
                "role": item.role,
                "content": item.content,
                "created_at": item.created_at,
                "tool_payload": item.tool_payload,
            }
            for item in records
        ],
    }


def derive_user_id(api_key: str) -> str:
    if not chat_store:
        return "user_ephemeral"
    return chat_store.make_user_id(api_key=api_key, salt=user_id_salt)


async def validate_model_connectivity(http_client: httpx.AsyncClient) -> dict[str, Any]:
    model_api_base = settings.model_api_base.rstrip("/")

    try:
        models_resp = await http_client.get(f"{model_api_base}/models")
        if models_resp.status_code < 400:
            payload = models_resp.json()
            if isinstance(payload, dict):
                data = payload.get("data", [])
                names = [item.get("id") for item in data if isinstance(item, dict)]
                if settings.model_name in names:
                    return {"ready": True, "detail": "model found", "checked_at": datetime.now(timezone.utc).isoformat()}
                return {
                    "ready": False,
                    "detail": f"model '{settings.model_name}' not found in provider list",
                    "checked_at": datetime.now(timezone.utc).isoformat(),
                }
    except Exception as exc:
        logger.warning("Failed /models check against model provider: %s", exc)

    try:
        probe = await http_client.post(
            f"{model_api_base}/chat/completions",
            json={
                "model": settings.model_name,
                "messages": [{"role": "user", "content": "ping"}],
                "max_tokens": 5,
                "stream": False,
            },
        )
    except Exception as exc:
        return {
            "ready": False,
            "detail": f"connection error: {exc}",
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }

    if probe.status_code >= 400:
        try:
            detail = probe.json()
        except Exception:
            detail = probe.text[:200]
        return {
            "ready": False,
            "detail": f"provider error ({probe.status_code}): {detail}",
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }

    return {"ready": True, "detail": "probe succeeded", "checked_at": datetime.now(timezone.utc).isoformat()}


@app.get("/live")
async def live_stream() -> StreamingResponse:

    async def event_generator():
        event_id = 0
        yield "retry: 2000\n\n"
        while True:
            event_id += 1
            payload = {
                "status": "connected",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "tools": len(await tool_manager.get_tools()),
            }
            yield f"id: {event_id}\n"
            yield "event: status\n"
            yield f"data: {json.dumps(payload)}\n\n"
            await asyncio.sleep(5)

    headers = {
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    }
    return StreamingResponse(event_generator(), media_type="text/event-stream", headers=headers)
