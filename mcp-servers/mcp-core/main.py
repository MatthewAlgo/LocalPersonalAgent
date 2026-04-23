from __future__ import annotations

import shlex
import subprocess
import sys
import os
from pathlib import Path

from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shared import confine_to_root  # noqa: E402
from shared.server_base import MCPServerBase  # noqa: E402

_DEFAULT_WORKSPACE_ROOT = Path(os.getenv("WORKSPACE_ROOT", "/workspace")).resolve()


class ListDirInput(BaseModel):
    path: str = Field(default=".")


class ReadFileInput(BaseModel):
    path: str


class WriteFileInput(BaseModel):
    path: str
    content: str


class SafeExecInput(BaseModel):
    command: str


class CoreDomainService:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def list_dir(self, request: ListDirInput) -> str:
        target = confine_to_root(self.root, request.path)
        if not target.exists():
            return f"Path not found: {target}"
        if not target.is_dir():
            return f"Not a directory: {target}"
        entries = sorted(item.name + ("/" if item.is_dir() else "") for item in target.iterdir())
        return "\n".join(entries)

    def read_file(self, request: ReadFileInput) -> str:
        target = confine_to_root(self.root, request.path)
        if not target.exists() or not target.is_file():
            return f"File not found: {target}"
        return target.read_text(encoding="utf-8")

    def write_file(self, request: WriteFileInput) -> str:
        target = confine_to_root(self.root, request.path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(request.content, encoding="utf-8")
        return f"Wrote {len(request.content)} bytes to {target}"

    def safe_exec(self, request: SafeExecInput) -> str:
        allowed_prefixes = (
            "ls",
            "pwd",
            "python -m pytest",
            "pytest",
            "git status",
            "git log",
        )
        if not request.command.strip().startswith(allowed_prefixes):
            return "Command not allowed by policy"

        parsed_command = shlex.split(request.command)
        result = subprocess.run(
            parsed_command,
            cwd=str(self.root),
            shell=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        output = (result.stdout or "") + ("\n" + result.stderr if result.stderr else "")
        return output.strip() or "(no output)"


def _safe_path(path: str) -> Path:
    """Backward-compatible helper retained for legacy tests/importers."""
    return confine_to_root(_DEFAULT_WORKSPACE_ROOT, path)


def build_server() -> MCPServerBase:
    workspace_root = Path(os.getenv("WORKSPACE_ROOT", "/workspace"))

    domain = CoreDomainService(workspace_root)
    server = MCPServerBase(server_name="mcp-core", port=8001)
    server.register_tool(name="list_dir", description="List entries under a workspace directory.", input_model=ListDirInput, handler=domain.list_dir)
    server.register_tool(name="read_file", description="Read a UTF-8 text file from the workspace.", input_model=ReadFileInput, handler=domain.read_file)
    server.register_tool(name="write_file", description="Write UTF-8 content to a file in the workspace.", input_model=WriteFileInput, handler=domain.write_file)
    server.register_tool(name="safe_exec", description="Execute a small allowlisted command in the workspace.", input_model=SafeExecInput, handler=domain.safe_exec)
    return server


if __name__ == "__main__":
    build_server().run()
