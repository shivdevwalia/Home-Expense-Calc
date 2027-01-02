from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[3]
LEGACY_ENV = ROOT.parent / "home-expense" / ".env"


class Settings(BaseSettings):
    # Read only server environment files. Never copy their contents into frontend configuration.
    model_config = SettingsConfigDict(
        env_file=(LEGACY_ENV, ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )
    environment: Literal["development", "test", "production"] = "development"
    database_url: SecretStr = SecretStr(
        "postgresql+psycopg://home_expense:local-development-only@127.0.0.1:5433/home_expense_v3"
    )
    allowed_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    allowed_hosts: list[str] = ["localhost", "127.0.0.1", "testserver"]
    public_origin: str = "http://localhost:3000"
    cookie_secure: bool = False
    session_days: int = 30
    household_timezone: str = "America/Toronto"
    openai_api_key: SecretStr = SecretStr("")
    openai_model: str = "gpt-4.1-mini"
    ai_max_steps: int = 8
    ai_max_output_tokens: int = 1500
    ai_timeout_seconds: int = 45
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    mail_from: str = "noreply@home-expense.local"

    @field_validator("database_url")
    @classmethod
    def postgres_only(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith("postgresql+psycopg://"):
            raise ValueError("V3 requires a PostgreSQL psycopg connection")
        # Windows tries "localhost" as ::1 first. Docker publishes only 127.0.0.1 and the attempt
        # hangs, so every new connection would wait for the whole connect timeout.
        url = make_url(value.get_secret_value())
        if url.host == "localhost":
            url = url.set(host="127.0.0.1")
            return SecretStr(url.render_as_string(hide_password=False))
        return value

    @model_validator(mode="after")
    def validate_deployment(self):
        if not 1 <= self.session_days <= 90:
            raise ValueError("Session duration must be between 1 and 90 days")
        if not 1 <= self.ai_max_steps <= 16 or not 1 <= self.ai_max_output_tokens <= 4096:
            raise ValueError("AI execution/token limits exceed supported bounds")
        if not 1 <= self.ai_timeout_seconds <= 120:
            raise ValueError("AI workflow timeout must be between 1 and 120 seconds")
        if self.environment == "production":
            if not self.cookie_secure or not self.public_origin.startswith("https://"):
                raise ValueError("Production requires secure cookies and an HTTPS public origin")
            if not self.allowed_origins or any(
                not origin.startswith("https://") for origin in self.allowed_origins
            ):
                raise ValueError("Production request origins must use HTTPS")
            if (
                not self.allowed_hosts
                or "testserver" in self.allowed_hosts
                or "*" in self.allowed_hosts
            ):
                raise ValueError("Production requires explicit backend hostnames")
            if "local-development-only" in self.database_url.get_secret_value():
                raise ValueError("Replace development database credentials before production")
        return self


@lru_cache
def settings() -> Settings:
    return Settings()
