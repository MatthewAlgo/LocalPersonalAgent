from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Index, Integer, MetaData, String, Table, Text, and_, create_engine, desc, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError


metadata = MetaData()

chat_threads = Table(
    "chat_threads",
    metadata,
    Column("thread_id", String(128), primary_key=True),
    Column("user_id", String(128), nullable=False, index=True),
    Column("workspace_path", Text, nullable=False, default="/workspace"),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("last_message_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False, index=True),
)

chat_messages = Table(
    "chat_messages",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("thread_id", String(128), ForeignKey("chat_threads.thread_id", ondelete="CASCADE"), nullable=False),
    Column("user_id", String(128), nullable=False, index=True),
    Column("role", String(32), nullable=False),
    Column("content", Text, nullable=False),
    Column("tool_payload", JSON, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

Index("ix_chat_messages_thread_created", chat_messages.c.thread_id, chat_messages.c.created_at)


@dataclass(frozen=True)
class ThreadSummary:
    thread_id: str
    workspace_path: str
    created_at: str
    updated_at: str
    last_message_at: str


@dataclass(frozen=True)
class MessageRecord:
    role: str
    content: str
    created_at: str
    tool_payload: dict[str, Any] | None = None


class ChatStore:
    def __init__(self, database_url: str, retention_days: int = 90) -> None:
        self._engine: Engine = create_engine(database_url, future=True, pool_pre_ping=True)
        self._retention_days = retention_days

    def init_schema(self) -> None:
        metadata.create_all(self._engine)

    def make_user_id(self, api_key: str, salt: str) -> str:
        digest = hashlib.sha256(f"{salt}:{api_key}".encode("utf-8")).hexdigest()
        return f"user_{digest[:24]}"

    def resolve_thread_id(self, user_id: str, requested_thread_id: str | None, workspace_path: str) -> str:
        thread_id = (requested_thread_id or "").strip()
        if thread_id and thread_id != "default":
            self._ensure_thread(user_id, thread_id, workspace_path)
            return thread_id

        existing = self._latest_thread_for_user(user_id)
        if existing:
            return existing

        return self.create_thread(user_id, workspace_path)

    def create_thread(self, user_id: str, workspace_path: str = "/workspace") -> str:
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(days=self._retention_days)
        thread_id = str(uuid.uuid4())

        with self._engine.begin() as conn:
            conn.execute(
                chat_threads.insert().values(
                    thread_id=thread_id,
                    user_id=user_id,
                    workspace_path=workspace_path,
                    created_at=now,
                    updated_at=now,
                    last_message_at=now,
                    expires_at=expires_at,
                )
            )
        return thread_id

    def append_message(
        self,
        user_id: str,
        thread_id: str,
        role: str,
        content: str,
        workspace_path: str,
        tool_payload: dict[str, Any] | None = None,
    ) -> None:
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(days=self._retention_days)

        with self._engine.begin() as conn:
            self._ensure_thread_tx(conn, user_id, thread_id, workspace_path, now, expires_at)
            conn.execute(
                chat_messages.insert().values(
                    thread_id=thread_id,
                    user_id=user_id,
                    role=role,
                    content=content,
                    tool_payload=tool_payload,
                    created_at=now,
                )
            )
            conn.execute(
                chat_threads.update()
                .where(chat_threads.c.thread_id == thread_id)
                .values(updated_at=now, last_message_at=now, expires_at=expires_at)
            )

    def get_recent_messages(self, user_id: str, thread_id: str, limit: int = 10) -> list[dict[str, str]]:
        with self._engine.begin() as conn:
            rows = conn.execute(
                select(chat_messages.c.role, chat_messages.c.content)
                .where(
                    and_(
                        chat_messages.c.user_id == user_id,
                        chat_messages.c.thread_id == thread_id,
                    )
                )
                .order_by(desc(chat_messages.c.id))
                .limit(limit)
            ).all()
        rows = list(reversed(rows))
        return [{"role": r.role, "content": r.content} for r in rows]

    def list_threads(self, user_id: str, limit: int = 50) -> list[ThreadSummary]:
        with self._engine.begin() as conn:
            rows = conn.execute(
                select(
                    chat_threads.c.thread_id,
                    chat_threads.c.workspace_path,
                    chat_threads.c.created_at,
                    chat_threads.c.updated_at,
                    chat_threads.c.last_message_at,
                )
                .where(chat_threads.c.user_id == user_id)
                .order_by(desc(chat_threads.c.updated_at))
                .limit(limit)
            ).all()

        return [
            ThreadSummary(
                thread_id=row.thread_id,
                workspace_path=row.workspace_path,
                created_at=_iso(row.created_at),
                updated_at=_iso(row.updated_at),
                last_message_at=_iso(row.last_message_at),
            )
            for row in rows
        ]

    def get_thread_messages(self, user_id: str, thread_id: str, limit: int = 500) -> list[MessageRecord]:
        with self._engine.begin() as conn:
            rows = conn.execute(
                select(
                    chat_messages.c.role,
                    chat_messages.c.content,
                    chat_messages.c.created_at,
                    chat_messages.c.tool_payload,
                )
                .where(
                    and_(
                        chat_messages.c.user_id == user_id,
                        chat_messages.c.thread_id == thread_id,
                    )
                )
                .order_by(chat_messages.c.id)
                .limit(limit)
            ).all()

        return [
            MessageRecord(
                role=row.role,
                content=row.content,
                created_at=_iso(row.created_at),
                tool_payload=row.tool_payload,
            )
            for row in rows
        ]

    def cleanup_expired(self) -> int:
        now = datetime.now(timezone.utc)
        with self._engine.begin() as conn:
            expired_ids = conn.execute(
                select(chat_threads.c.thread_id).where(chat_threads.c.expires_at < now)
            ).scalars().all()
            if not expired_ids:
                return 0

            conn.execute(chat_messages.delete().where(chat_messages.c.thread_id.in_(expired_ids)))
            result = conn.execute(chat_threads.delete().where(chat_threads.c.thread_id.in_(expired_ids)))
            return int(result.rowcount or 0)

    def _latest_thread_for_user(self, user_id: str) -> str | None:
        with self._engine.begin() as conn:
            row = conn.execute(
                select(chat_threads.c.thread_id)
                .where(chat_threads.c.user_id == user_id)
                .order_by(desc(chat_threads.c.updated_at))
                .limit(1)
            ).first()
        return row.thread_id if row else None

    def _ensure_thread(self, user_id: str, thread_id: str, workspace_path: str) -> None:
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(days=self._retention_days)
        with self._engine.begin() as conn:
            self._ensure_thread_tx(conn, user_id, thread_id, workspace_path, now, expires_at)

    @staticmethod
    def _ensure_thread_tx(conn: Any, user_id: str, thread_id: str, workspace_path: str, now: datetime, expires_at: datetime) -> None:
        row = conn.execute(
            select(chat_threads.c.thread_id, chat_threads.c.user_id).where(chat_threads.c.thread_id == thread_id)
        ).first()
        if row is None:
            conn.execute(
                chat_threads.insert().values(
                    thread_id=thread_id,
                    user_id=user_id,
                    workspace_path=workspace_path,
                    created_at=now,
                    updated_at=now,
                    last_message_at=now,
                    expires_at=expires_at,
                )
            )
            return

        if row.user_id != user_id:
            raise ValueError("Thread does not belong to this user.")


def _iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def create_chat_store(database_url: str | None, retention_days: int = 90) -> ChatStore | None:
    if not database_url:
        return None
    try:
        return ChatStore(database_url=database_url, retention_days=retention_days)
    except SQLAlchemyError:
        return None
