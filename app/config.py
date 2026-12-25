"""Every setting in one place. Values come from the .env file, or the defaults below."""

from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # "ollama" runs the AI on this computer. "online" uses a hosted AI.
    ai_provider: Literal["ollama", "online"] = "ollama"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:8b"
    online_url: str = "https://openrouter.ai/api/v1"
    online_model: str = "qwen/qwen3.5-9b"
    online_api_key: SecretStr = SecretStr("")

    # SQLite needs no setup. Docker switches this to PostgreSQL.
    database_url: str = "sqlite:///margaret.db"

    # Limits for a public website. 0 means no limit.
    calls_per_visitor_per_day: int = 0
    calls_per_day: int = 0
    live_calls: int = 3
    visitor_salt: str = "change-me"

    # Leave these empty and the family email is only shown on the screen.
    alert_email: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")


settings = Settings()
