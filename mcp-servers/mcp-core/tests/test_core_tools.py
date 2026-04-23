import importlib.util
from pathlib import Path


def _load_module():
    path = Path(__file__).resolve().parents[1] / "main.py"
    spec = importlib.util.spec_from_file_location("mcp_core_main", path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def test_safe_path_rejects_parent_traversal():
    module = _load_module()
    try:
        module._safe_path("../../etc/passwd")
        assert False
    except ValueError:
        assert True
