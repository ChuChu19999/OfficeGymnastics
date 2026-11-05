from pathlib import Path
from typing import Annotated, Any
from pydantic import BeforeValidator, PostgresDsn
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

env_path = Path(__file__).parent.parent / ".env"


def _split_cors_values(value: Any) -> Any:
    """Разобрать CORS-строку из env: '*' или список по пробелам."""
    if isinstance(value, str):
        if value == "*":
            return ["*"]
        if not value.strip():
            return []
        return [item.strip() for item in value.split(" ") if item.strip()]
    return value


CorsSpaceSeparated = Annotated[list[str], NoDecode, BeforeValidator(_split_cors_values)]


class Settings(BaseSettings):
    """Настройки приложения из переменных окружения."""

    model_config = SettingsConfigDict(env_file=str(env_path), case_sensitive=True)

    DEBUG: bool = False

    DATABASE_URL: PostgresDsn
    POSTGRES_DB_SCHEMA: str = "public"

    CORS_ALLOWED_ORIGINS: CorsSpaceSeparated = ["*"]
    CORS_ALLOW_METHODS: CorsSpaceSeparated = ["*"]
    CORS_ALLOW_HEADERS: CorsSpaceSeparated = ["*"]
    CORS_ALLOW_CREDENTIALS: bool = False

    KEYCLOAK_PUBLIC_KEY_URL: str = ""

    AGENT_SHARED_TOKEN: str = ""
    APP_TIMEZONE: str = "Asia/Yekaterinburg"

    # TTL недоставленных уведомлений, отдаваемых при register.
    PENDING_DELIVERY_TTL_HOURS: int = 24
    # Таймаут HTTP POST webhook на агент.
    AGENT_WEBHOOK_TIMEOUT_SECONDS: float = 5.0
    # Интервал серверного прогона расписания.
    SCHEDULE_TICK_INTERVAL_SECONDS: int = 60

    CERT_PATH: str = ""


settings = Settings()  # type: ignore[call-arg]


def get_database_schema() -> str:
    """Вернуть имя схемы базы данных."""
    return settings.POSTGRES_DB_SCHEMA
