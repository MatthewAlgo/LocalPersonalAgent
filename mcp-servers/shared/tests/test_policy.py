import sys
from pathlib import Path

import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from shared.policy import confine_to_root, host_allowed, parse_allowlist  # noqa: E402


def test_confine_to_root_rejects_parent_traversal(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()

    with pytest.raises(ValueError):
        confine_to_root(root, "../../etc/passwd")


def test_confine_to_root_rejects_symlink_escape(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "link").symlink_to(outside, target_is_directory=True)

    with pytest.raises(ValueError):
        confine_to_root(root, "link/secret.txt")


def test_parse_allowlist_handles_wildcard_and_explicit_hosts():
    assert parse_allowlist("*") == ("*",)
    assert parse_allowlist(" example.com, api.example.com ") == ("example.com", "api.example.com")


def test_host_allowed_matches_explicit_hosts_and_subdomains():
    allowlist = parse_allowlist("example.com")

    assert host_allowed("https://example.com/path", allowlist) is True
    assert host_allowed("https://api.example.com/path", allowlist) is True
    assert host_allowed("https://bad-example.com/path", allowlist) is False
