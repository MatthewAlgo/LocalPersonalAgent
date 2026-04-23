from typing import Any


def inject_workspace_args(tool_name: str, arguments: dict[str, Any], workspace_path: str) -> dict[str, Any]:
    """
    Inject workspace_path into known path fields if they aren't already set.
    Heuristically matches common path fields (path, repo_path, root).
    """
    safe_workspace = workspace_path.strip() or "/workspace"
    merged = dict(arguments)

    # Automatically map to common filesystem field names used by MCP servers
    path_fields = {"path", "repo_path", "root_path", "directory"}
    
    for field in path_fields:
        if field in merged and not merged[field]:
            merged[field] = safe_workspace
        elif field not in merged:
            # For tools we know need it but didn't provide it
            # In a more robust implementation, we'd check the Tool's input_schema
            pass

    # Backup for current toolset compatibility
    if tool_name in {"list_dir", "read_file", "write_file", "git_status", "git_log", "git_branch"}:
        target_field = "repo_path" if "git" in tool_name else "path"
        if merged.get(target_field) in {None, "", "."}:
            merged[target_field] = safe_workspace

    return merged
