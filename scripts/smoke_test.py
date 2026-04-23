#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

import httpx


def fail(message: str) -> None:
    print(f"[FAIL] {message}")
    sys.exit(1)


def ok(message: str) -> None:
    print(f"[OK] {message}")


def post_chat(
    client: httpx.Client,
    orchestrator_url: str,
    api_key: str,
    message: str,
    thread_id: str,
    workspace_path: str,
) -> dict[str, Any]:
    resp = client.post(
        f"{orchestrator_url}/chat",
        headers={"X-API-Key": api_key},
        json={
            "message": message,
            "thread_id": thread_id,
            "allow_tools": True,
            "workspace_path": workspace_path,
        },
        timeout=180.0,
    )
    if resp.status_code >= 400:
        fail(f"/chat failed ({resp.status_code}): {resp.text[:500]}")
    data = resp.json()
    if not data.get("ok"):
        fail(f"/chat returned non-ok payload: {json.dumps(data)[:500]}")
    return data


def assert_sse_online(client: httpx.Client, orchestrator_url: str) -> None:
    with client.stream("GET", f"{orchestrator_url}/live", timeout=20.0) as response:
        if response.status_code >= 400:
            fail(f"SSE /live failed ({response.status_code}): {response.text[:500]}")

        saw_data = False
        for line in response.iter_lines():
            if not line:
                continue
            if isinstance(line, bytes):
                line = line.decode("utf-8", errors="replace")
            if line.startswith("data:"):
                saw_data = True
                break

        if not saw_data:
            fail("SSE /live connected but no data frame was received")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run LocalPersonalAgent smoke checks")
    parser.add_argument("--orchestrator-url", default="http://localhost:8010")
    parser.add_argument("--api-key", default="local-agent-secret")
    parser.add_argument("--workspace-path", default="/workspace")
    args = parser.parse_args()

    with httpx.Client() as client:
        health = client.get(f"{args.orchestrator_url}/health", timeout=30.0)
        if health.status_code >= 400:
            fail(f"health check failed ({health.status_code}): {health.text[:500]}")
        health_payload = health.json()
        ok(
            "orchestrator health reachable "
            f"model={health_payload.get('model_name')} e2b_enabled={health_payload.get('e2b_enabled')}"
        )

        assert_sse_online(client, args.orchestrator_url)
        ok("SSE /live stream emitted events")

        if not health_payload.get("e2b_enabled"):
            fail("E2B is disabled. Set E2B_API_KEY in .env before running smoke test.")

        # 1) Basic LLM call
        basic = post_chat(
            client=client,
            orchestrator_url=args.orchestrator_url,
            api_key=args.api_key,
            message="Hello, are you online?",
            thread_id="",
            workspace_path=args.workspace_path,
        )
        if not str(basic.get("reply", "")).strip():
            fail("basic LLM call returned empty reply")
        ok("basic LLM generation succeeded")

        thread_id = basic.get("thread_id", "")

        # 2) E2B execution path
        e2b_prompt = (
            "Write and execute a Python script to calculate the first 20 Fibonacci numbers. "
            "Return the execution output."
        )
        code_exec = post_chat(
            client=client,
            orchestrator_url=args.orchestrator_url,
            api_key=args.api_key,
            message=e2b_prompt,
            thread_id=thread_id,
            workspace_path=args.workspace_path,
        )

        msgs = client.get(
            f"{args.orchestrator_url}/threads/{code_exec['thread_id']}/messages",
            headers={"X-API-Key": args.api_key},
            timeout=60.0,
        )
        if msgs.status_code >= 400:
            fail(f"cannot inspect thread messages ({msgs.status_code}): {msgs.text[:500]}")
        messages = msgs.json().get("messages", [])
        has_e2b_trace = any(
            isinstance(item, dict)
            and isinstance(item.get("tool_payload"), dict)
            and item.get("tool_payload", {}).get("server") == "e2b"
            for item in messages
        )
        if not has_e2b_trace:
            fail("no E2B trace found in thread messages; execution path may be broken")
        ok("E2B execution path validated from persisted thread traces")

        # 3) MCP git route
        git_prompt = "What branch am I on in the workspace? Use git tools to check."
        git_result = post_chat(
            client=client,
            orchestrator_url=args.orchestrator_url,
            api_key=args.api_key,
            message=git_prompt,
            thread_id=code_exec["thread_id"],
            workspace_path=args.workspace_path,
        )
        tool = git_result.get("tool_used") or {}
        details = tool.get("details") if isinstance(tool, dict) else None
        used_git = False
        if isinstance(details, list):
            used_git = any(isinstance(item, dict) and item.get("server") == "git" for item in details)
        if not used_git and tool.get("server") != "git":
            # Some model responses can omit tool_used even when MCP calls happened.
            # Fall back to persisted trace inspection for deterministic verification.
            msgs = client.get(
                f"{args.orchestrator_url}/threads/{git_result['thread_id']}/messages",
                headers={"X-API-Key": args.api_key},
                timeout=60.0,
            )
            if msgs.status_code >= 400:
                fail(f"cannot inspect thread messages ({msgs.status_code}): {msgs.text[:500]}")
            messages = msgs.json().get("messages", [])
            used_git = any(
                isinstance(item, dict)
                and isinstance(item.get("tool_payload"), dict)
                and item.get("tool_payload", {}).get("server") == "git"
                for item in messages
            )
        if not used_git:
            fail("MCP git routing not observed in chat response or persisted thread traces")
        ok("MCP git routing validated")

    print("[DONE] smoke test completed successfully")


if __name__ == "__main__":
    main()
