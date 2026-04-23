from __future__ import annotations

import atexit
import json
import logging
import os
import sys
import time
from pathlib import Path

import redis
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shared.server_base import MCPServerBase  # noqa: E402

logger = logging.getLogger("mcp-data")


class NoArgs(BaseModel):
    pass


class QuerySelectInput(BaseModel):
    sql: str = Field(..., min_length=1)


class RedisGetInput(BaseModel):
    key: str = Field(..., min_length=1)


class RedisSetInput(BaseModel):
    key: str = Field(..., min_length=1)
    value: str
    ttl_seconds: int = Field(default=0, ge=0)


class DataDomainService:
    def __init__(self, database_url: str, redis_url: str) -> None:
        self.db_pool: ThreadedConnectionPool | None = None
        self.redis_client = redis.from_url(redis_url, decode_responses=True)
        self._connect_db_with_retry(database_url)

    def _connect_db_with_retry(self, database_url: str) -> None:
        for attempt in range(1, 11):
            try:
                self.db_pool = ThreadedConnectionPool(1, 20, database_url)
                logger.info("Connected to Postgres on attempt %s", attempt)
                return
            except Exception as exc:
                logger.warning("Postgres connection attempt %s failed: %s", attempt, exc)
                time.sleep(2)

        raise RuntimeError("Failed to connect to Postgres after 10 attempts")

    def close(self) -> None:
        if self.db_pool:
            self.db_pool.closeall()
        self.redis_client.close()

    def list_tables(self, _: NoArgs) -> str:
        if not self.db_pool:
            return "Error: database unavailable"

        query = "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY table_name"
        conn = self.db_pool.getconn()
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query)
                return json.dumps(cur.fetchall(), default=str)
        finally:
            self.db_pool.putconn(conn)

    def query_select(self, request: QuerySelectInput) -> str:
        if not self.db_pool:
            return "Error: database unavailable"

        if not request.sql.strip().lower().startswith("select"):
            return "Only SELECT queries are allowed"

        conn = self.db_pool.getconn()
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(request.sql)
                rows = cur.fetchmany(100)
                return json.dumps(rows, default=str)
        finally:
            self.db_pool.putconn(conn)

    def redis_get(self, request: RedisGetInput) -> str:
        value = self.redis_client.get(request.key)
        return value if value is not None else "(nil)"

    def redis_set(self, request: RedisSetInput) -> str:
        if request.ttl_seconds > 0:
            self.redis_client.set(request.key, request.value, ex=request.ttl_seconds)
        else:
            self.redis_client.set(request.key, request.value)
        return "ok"


def build_server() -> MCPServerBase:
    database_url = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@postgres:5432/mcp_agents")
    redis_url = os.getenv("REDIS_URL", "redis://redis:6379/0")

    domain = DataDomainService(database_url, redis_url)
    atexit.register(domain.close)

    server = MCPServerBase(server_name="mcp-data", port=8003)
    server.register_tool(name="list_tables", description="List all public tables in Postgres.", input_model=NoArgs, handler=domain.list_tables)
    server.register_tool(name="query_select", description="Execute a read-only SELECT query in Postgres.", input_model=QuerySelectInput, handler=domain.query_select)
    server.register_tool(name="redis_get", description="Get a value by key from Redis.", input_model=RedisGetInput, handler=domain.redis_get)
    server.register_tool(name="redis_set", description="Set a value in Redis with optional TTL.", input_model=RedisSetInput, handler=domain.redis_set)
    return server


if __name__ == "__main__":
    build_server().run()
