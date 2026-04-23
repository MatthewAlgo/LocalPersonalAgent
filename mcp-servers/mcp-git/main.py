from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shared import confine_to_root  # noqa: E402
from shared.server_base import MCPServerBase  # noqa: E402


class RepoInput(BaseModel):
    repo_path: str = Field(default="")


class GitLogInput(RepoInput):
    limit: int = Field(default=10, ge=1, le=50)


class GitDomainService:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def _repo_path(self, repo_path: str) -> Path:
        path = repo_path.strip() or "."
        return confine_to_root(self.root, path)

    @staticmethod
    def _run_git(args: list[str], repo: Path) -> str:
        result = subprocess.run(
            ["git", *args],
            cwd=str(repo),
            capture_output=True,
            text=True,
            timeout=30,
        )
        stdout = result.stdout.strip()
        stderr = result.stderr.strip()
        if result.returncode != 0:
            return f"error: {stderr or stdout}"
        return stdout or "ok"

    def git_status(self, request: RepoInput) -> str:
        return self._run_git(["status", "--short", "--branch"], self._repo_path(request.repo_path))

    def git_log(self, request: GitLogInput) -> str:
        return self._run_git(["log", "--oneline", f"-{request.limit}"], self._repo_path(request.repo_path))

    def git_branch(self, request: RepoInput) -> str:
        return self._run_git(["branch", "--list"], self._repo_path(request.repo_path))


def build_server() -> MCPServerBase:
    root = Path(os.getenv("GIT_SAFE_ROOT", "/workspace"))
    domain = GitDomainService(root)
    server = MCPServerBase(server_name="mcp-git", port=8004)
    server.register_tool(name="git_status", description="Show git status for a repository.", input_model=RepoInput, handler=domain.git_status)
    server.register_tool(name="git_log", description="Show recent git commits.", input_model=GitLogInput, handler=domain.git_log)
    server.register_tool(name="git_branch", description="List repository branches.", input_model=RepoInput, handler=domain.git_branch)
    return server


if __name__ == "__main__":
    build_server().run()
