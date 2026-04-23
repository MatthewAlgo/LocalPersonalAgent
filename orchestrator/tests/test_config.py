import pytest
from pydantic import ValidationError

from src.config import OrchestratorSettings


def test_orchestrator_settings_requires_required_env(monkeypatch):
    monkeypatch.delenv("MODEL_API_BASE", raising=False)
    monkeypatch.delenv("MODEL_NAME", raising=False)
    monkeypatch.delenv("ORCHESTRATOR_API_KEY", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)

    with pytest.raises(ValidationError):
        OrchestratorSettings()
