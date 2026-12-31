"""All settings come from environment variables or the local .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    gemini_api_key: SecretStr = SecretStr("")
    alumnx_mcp_url: SecretStr = SecretStr("")
    database_url: SecretStr
    session_secret: SecretStr
    dashboard_password: SecretStr

    agent_model: str = "gemini-3.5-flash-lite"
    light_model: str = "gemini-3.5-flash-lite"
    embedding_model: str = "gemini-embedding-2"
    embedding_dim: int = 768

    max_tool_calls: int = 4
    messages_per_hour: int = 40
    daily_cost_limit_usd: float = 1.0
    max_resume_mb: int = 5


@lru_cache
def get_settings() -> Settings:
    return Settings()
