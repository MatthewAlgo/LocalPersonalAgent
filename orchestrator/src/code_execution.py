from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from typing import Any


PYTHON_BLOCK_RE = re.compile(r"```python\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def extract_python_blocks(text: str) -> list[str]:
    return [match.group(1).strip() for match in PYTHON_BLOCK_RE.finditer(text or "") if match.group(1).strip()]


@dataclass
class ExecutionResult:
    ok: bool
    stdout: str
    stderr: str
    details: dict[str, Any]


class E2BCodeExecutor:
    def __init__(self, api_key: str = "", timeout_seconds: int = 60) -> None:
        self.api_key = api_key.strip()
        self.timeout_seconds = max(10, timeout_seconds)

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    async def execute_python(self, code: str) -> ExecutionResult:
        if not self.enabled:
            return ExecutionResult(
                ok=False,
                stdout="",
                stderr="E2B execution is disabled (missing E2B_API_KEY).",
                details={"provider": "e2b", "enabled": False},
            )

        try:
            from e2b_code_interpreter import Sandbox
        except Exception as exc:
            return ExecutionResult(
                ok=False,
                stdout="",
                stderr=f"E2B SDK unavailable: {exc}",
                details={"provider": "e2b", "enabled": True},
            )

        def _run() -> ExecutionResult:
            sandbox = Sandbox(api_key=self.api_key, timeout=self.timeout_seconds)
            try:
                execution = sandbox.run_code(code)
                logs = getattr(execution, "logs", None)

                stdout_lines = []
                stderr_lines = []
                if logs is not None:
                    stdout_lines = list(getattr(logs, "stdout", []) or [])
                    stderr_lines = list(getattr(logs, "stderr", []) or [])

                error_obj = getattr(execution, "error", None)
                if error_obj:
                    stderr_lines.append(str(error_obj))

                return ExecutionResult(
                    ok=not bool(error_obj),
                    stdout="\n".join(str(item) for item in stdout_lines).strip(),
                    stderr="\n".join(str(item) for item in stderr_lines).strip(),
                    details={"provider": "e2b", "enabled": True},
                )
            finally:
                try:
                    sandbox.kill()
                except Exception:
                    pass

        return await asyncio.to_thread(_run)
