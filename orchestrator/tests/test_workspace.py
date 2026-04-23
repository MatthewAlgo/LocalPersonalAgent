from src.workspace import inject_workspace_args


def test_inject_workspace_for_filesystem_tools() -> None:
    result = inject_workspace_args("list_dir", {}, "/workspace/projectA")
    assert result["path"] == "/workspace/projectA"


def test_inject_workspace_for_git_tools() -> None:
    result = inject_workspace_args("git_status", {}, "/workspace/projectB")
    assert result["repo_path"] == "/workspace/projectB"
