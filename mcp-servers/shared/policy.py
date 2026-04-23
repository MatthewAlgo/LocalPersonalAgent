from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse


def confine_to_root(root: Path, path: str) -> Path:
    root_real = root.resolve()
    candidate = (root_real / path) if not Path(path).is_absolute() else Path(path)
    candidate_real = candidate.resolve()
    if root_real != candidate_real and root_real not in candidate_real.parents:
        raise ValueError("Path outside workspace root is not allowed")
    return candidate_real


def parse_allowlist(raw: str) -> tuple[str, ...]:
    items = tuple(item.strip().lower() for item in raw.split(",") if item.strip())
    return items


def host_allowed(url: str, allowlist: tuple[str, ...]) -> bool:
    if "*" in allowlist:
        return True
    host = (urlparse(url).hostname or "").lower()
    return any(host == allowed or host.endswith(f".{allowed}") for allowed in allowlist)
