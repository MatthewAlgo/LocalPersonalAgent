import asyncio
import json
import logging
import os
from typing import Any

import httpx
import redis
from fastapi import HTTPException

from src.code_execution import E2BCodeExecutor, extract_python_blocks
from src.llm_client import LLMClient
from src.persistence import ChatStore
from src.utils import extract_json_candidate
from src.workspace import inject_workspace_args

logger = logging.getLogger(__name__)


class AgentService:
    def __init__(
        self,
        redis_client: redis.Redis,
        http_client: httpx.AsyncClient,
        tool_manager: Any,
        model_api_base: str,
        model_name: str,
        chat_store: ChatStore | None = None,
        user_id: str = "anonymous",
        max_model_retries: int = 2,
        retry_base_ms: int = 300,
        fallback_model_names: list[str] | None = None,
        code_executor: E2BCodeExecutor | None = None,
    ):
        self.redis = redis_client
        self.http = http_client
        self.tool_manager = tool_manager
        self.model_api_base = model_api_base
        self.model_name = model_name
        self.prompt_dir = os.path.join(os.path.dirname(__file__), "prompts")
        self.chat_store = chat_store
        self.user_id = user_id
        self.max_model_retries = max(0, max_model_retries)
        self.retry_base_ms = max(50, retry_base_ms)
        self.llm_client = LLMClient(
            http_client=http_client,
            model_api_base=model_api_base,
            model_name=model_name,
            fallback_models=fallback_model_names or [],
            max_retries=self.max_model_retries,
            retry_base_ms=self.retry_base_ms,
        )
        self.code_executor = code_executor

    def _load_prompt(self, name: str, **kwargs) -> str:
        path = os.path.join(self.prompt_dir, f"{name}.md")
        try:
            with open(path, "r") as f:
                content = f.read()
            for key, value in kwargs.items():
                content = content.replace(f"{{{{{key}}}}}", value)
            return content
        except Exception as exc:
            logger.error("Failed to load prompt %s: %s", name, exc)
            return "You are a helpful assistant."

    def _build_system_prompt(self, tool_catalog: list[dict[str, Any]]) -> str:
        safe_tools = [t for t in tool_catalog if t["name"] != "__error__"]
        return self._load_prompt("system_prompt", tool_catalog=json.dumps(safe_tools, indent=2))

    async def _model_chat(self, messages: list[dict[str, str]]) -> dict[str, str]:
        try:
            response = await self.llm_client.chat(messages)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        return {
            "content": response.content,
            "reasoning": response.reasoning,
        }

    async def _append_code_execution_context(self, thread_id: str, assistant_text: str, workspace_path: str) -> None:
        if not self.code_executor:
            return

        blocks = extract_python_blocks(assistant_text)
        if not blocks:
            return

        execution = await self.code_executor.execute_python(blocks[0])
        execution_summary = (
            "Code execution result\n"
            f"ok: {execution.ok}\n"
            f"stdout:\n{execution.stdout or '(none)'}\n"
            f"stderr:\n{execution.stderr or '(none)'}"
        )

        self._append_history(
            thread_id,
            "user",
            execution_summary,
            workspace_path,
            tool_payload={
                "server": "e2b",
                "tool": "python_exec",
                "arguments": {"code": blocks[0]},
                "result": {
                    "ok": execution.ok,
                    "stdout": execution.stdout,
                    "stderr": execution.stderr,
                    "details": execution.details,
                },
            },
        )

    def _get_history_key(self, thread_id: str) -> str:
        return f"chat_history:{self.user_id}:{thread_id}"

    def _get_history_window(self, thread_id: str, window_size: int = 10) -> list[dict[str, str]]:
        history_key = self._get_history_key(thread_id)
        history: list[dict[str, str]] = []

        try:
            raw_items = self.redis.lrange(history_key, -window_size, -1)
            for item in raw_items:
                try:
                    parsed = json.loads(item)
                    if isinstance(parsed, dict) and "role" in parsed and "content" in parsed:
                        history.append({"role": str(parsed["role"]), "content": str(parsed["content"])})
                except json.JSONDecodeError:
                    continue
        except Exception as exc:
            logger.warning("Failed to read chat history from Redis: %s", exc)

        if history:
            return history

        if not self.chat_store:
            return history

        try:
            history = self.chat_store.get_recent_messages(self.user_id, thread_id, limit=window_size)
            if history:
                pipe = self.redis.pipeline(transaction=False)
                for item in history:
                    pipe.rpush(history_key, json.dumps(item))
                pipe.expire(history_key, 3600 * 24 * 7)
                pipe.execute()
        except Exception as exc:
            logger.warning("Failed to load fallback chat history from Postgres: %s", exc)

        return history

    def _append_history(
        self,
        thread_id: str,
        role: str,
        content: str,
        workspace_path: str = "/workspace",
        tool_payload: dict[str, Any] | None = None,
    ) -> None:
        history_key = self._get_history_key(thread_id)
        msg = json.dumps({"role": role, "content": content})

        try:
            self.redis.rpush(history_key, msg)
            self.redis.expire(history_key, 3600 * 24 * 7)
        except Exception as exc:
            logger.warning("Failed to append chat history to Redis: %s", exc)

        if self.chat_store:
            try:
                self.chat_store.append_message(
                    user_id=self.user_id,
                    thread_id=thread_id,
                    role=role,
                    content=content,
                    workspace_path=workspace_path,
                    tool_payload=tool_payload,
                )
            except Exception as exc:
                logger.warning("Failed to append chat history to Postgres: %s", exc)

    async def _execute_tool(self, server: str, tool_name: str, arguments: dict, workspace_path: str) -> dict:
        arguments = inject_workspace_args(tool_name, arguments, workspace_path)
        return await self.tool_manager.call_tool(server, tool_name, arguments)

    async def run_chat(
        self,
        message: str,
        thread_id: str,
        allow_tools: bool,
        workspace_path: str = "/workspace",
    ) -> dict[str, Any]:
        action_log = []
        effective_thread_id = thread_id

        if self.chat_store:
            effective_thread_id = self.chat_store.resolve_thread_id(
                user_id=self.user_id,
                requested_thread_id=thread_id,
                workspace_path=workspace_path,
            )

        self._append_history(effective_thread_id, "user", message, workspace_path)

        tool_catalog = await self.tool_manager.get_tools() if allow_tools else []
        system_prompt = self._build_system_prompt(tool_catalog)

        context_window = self._get_history_window(effective_thread_id, window_size=10)
        current_messages = [{"role": "system", "content": system_prompt}] + context_window

        action_log.append("> **Analyze**: Determining the best approach.")
        model_res = await self._model_chat(current_messages)
        content, reasoning = model_res["content"], model_res["reasoning"]

        if reasoning:
            action_log.append(f"> **Reasoning**: {reasoning}")

        full_text = f"{reasoning}\n{content}".strip()
        parsed = extract_json_candidate(full_text)

        if not parsed:
            action_log.append("> **Refine**: Action JSON missing. Retrying...")
            model_res = await self._model_chat(
                current_messages
                + [
                    {"role": "assistant", "content": full_text},
                    {"role": "user", "content": "Please provide the required JSON block for your action."},
                ]
            )
            content = model_res["content"]
            parsed = extract_json_candidate(f"{model_res['reasoning']}\n{content}")

        if not parsed:
            await self._append_code_execution_context(effective_thread_id, content, workspace_path)
            self._append_history(effective_thread_id, "assistant", content, workspace_path)
            return {
                "ok": True,
                "thread_id": effective_thread_id,
                "reply": content,
                "tool_used": None,
            }

        actions = parsed if isinstance(parsed, list) else [parsed]
        tool_calls = [a for a in actions if a.get("action") == "tool_call"]

        if not tool_calls:
            final_action = next((a for a in actions if a.get("action") == "final"), None)
            reply = final_action.get("content", content) if final_action else content
            await self._append_code_execution_context(effective_thread_id, reply, workspace_path)
            self._append_history(effective_thread_id, "assistant", reply, workspace_path)
            return {
                "ok": True,
                "thread_id": effective_thread_id,
                "reply": reply,
                "tool_used": None,
            }

        action_log.append(f"> **Tool Calls**: Executing {len(tool_calls)} tools in parallel.")

        tasks = []
        for call in tool_calls:
            server, tool_name = call.get("server"), call.get("tool")
            arguments = call.get("arguments", {})
            tasks.append(self._execute_tool(server, tool_name, arguments, workspace_path))
            action_log.append(f">   - `{tool_name}` on `{server}`.")

        tool_results = await asyncio.gather(*tasks)

        for i, res in enumerate(tool_results):
            call = tool_calls[i]
            if res["ok"]:
                action_log.append(f"> **Result ({call.get('tool')})**: Success.")
            else:
                action_log.append(f"> **Error ({call.get('tool')})**: {res['content']}")

            self._append_history(
                effective_thread_id,
                "assistant",
                f"Executed {call.get('tool')} on {call.get('server')}",
                workspace_path,
            )
            self._append_history(
                effective_thread_id,
                "user",
                f"Tool ({call.get('tool')}) output:\n{res['content']}",
                workspace_path,
                tool_payload={
                    "server": call.get("server"),
                    "tool": call.get("tool"),
                    "arguments": call.get("arguments", {}),
                    "result": res,
                },
            )

        action_log.append("> **Synthesis**: Formulating final answer.")
        final_res = await self._model_chat(
            [
                {
                    "role": "system",
                    "content": "You are LocalPersonalAgent. Provide a detailed Markdown final answer based on the tool results.",
                },
                *self._get_history_window(effective_thread_id, window_size=6),
                {"role": "user", "content": "Summarize findings and answer the original request."},
            ]
        )

        final_reply = final_res["content"]
        parsed_final = extract_json_candidate(f"{final_res['reasoning']}\n{final_res['content']}")
        if isinstance(parsed_final, dict) and parsed_final.get("action") == "final":
            final_reply = str(parsed_final.get("content", final_reply))
        self._append_history(effective_thread_id, "assistant", final_reply, workspace_path)

        return {
            "ok": True,
            "thread_id": effective_thread_id,
            "reply": final_reply,
            "tool_used": {
                "count": len(tool_calls),
                "server": tool_calls[0].get("server") if tool_calls else None,
                "tool": tool_calls[0].get("tool") if tool_calls else None,
                "result": tool_results[0].get("content") if tool_results else None,
                "details": [
                    {"server": tc.get("server"), "tool": tc.get("tool"), "result": tr["content"]}
                    for tc, tr in zip(tool_calls, tool_results)
                ],
            },
        }
