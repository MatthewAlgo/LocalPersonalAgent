from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class OrchestratorSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", enable_decoding=False)

    model_api_base: str = Field(alias="MODEL_API_BASE")
    model_name: str = Field(alias="MODEL_NAME")
    model_fallback_names: list[str] = Field(default_factory=lambda: ["gemma:7b", "gemma:2b"], alias="MODEL_FALLBACK_NAMES")
    orchestrator_api_key: str = Field(alias="ORCHESTRATOR_API_KEY")
    redis_url: str = Field(alias="REDIS_URL")
    database_url: str = Field(default="", alias="DATABASE_URL")
    allowed_origins: list[str] = Field(default_factory=lambda: ["*"], alias="ALLOWED_ORIGINS")
    internal_service_token: str = Field(default="", alias="INTERNAL_SERVICE_TOKEN")
    run_queue_capacity: int = Field(default=4, alias="RUN_QUEUE_CAPACITY")
    user_id_salt: str = Field(default="", alias="USER_ID_SALT")
    chat_retention_days: int = Field(default=90, alias="CHAT_RETENTION_DAYS")
    model_request_max_retries: int = Field(default=2, alias="MODEL_REQUEST_MAX_RETRIES")
    model_request_retry_base_ms: int = Field(default=300, alias="MODEL_REQUEST_RETRY_BASE_MS")
    e2b_api_key: str = Field(default="", alias="E2B_API_KEY")
    e2b_timeout_seconds: int = Field(default=60, alias="E2B_TIMEOUT_SECONDS")

    mcp_core_url: str = Field(default="http://mcp-core:8001/sse", alias="MCP_CORE_URL")
    mcp_web_url: str = Field(default="http://mcp-web:8002/sse", alias="MCP_WEB_URL")
    mcp_data_url: str = Field(default="http://mcp-data:8003/sse", alias="MCP_DATA_URL")
    mcp_git_url: str = Field(default="http://mcp-git:8004/sse", alias="MCP_GIT_URL")

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _parse_allowed_origins(cls, value: object) -> list[str]:
        if value is None:
            return ["*"]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str):
            parsed = _split_csv(value)
            return parsed or ["*"]
        return [str(value)]

    @field_validator("model_fallback_names", mode="before")
    @classmethod
    def _parse_model_fallback_names(cls, value: object) -> list[str]:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str):
            return _split_csv(value)
        return [str(value)]

    def mcp_servers(self) -> dict[str, str]:
        return {
            "core": self.mcp_core_url,
            "web": self.mcp_web_url,
            "data": self.mcp_data_url,
            "git": self.mcp_git_url,
        }


def load_settings() -> OrchestratorSettings:
    return OrchestratorSettings()
