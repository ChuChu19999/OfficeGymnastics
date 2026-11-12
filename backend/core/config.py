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

    JWT_SELF_SIGNED_SECRET: str = ""
    JWT_SELF_SIGNED_ISSUER: str = ""

    # BFF-сессия (подписанная cookie). Без секрета SessionMiddleware не поднимать.
    SESSION_SECRET: str = ""
    SESSION_COOKIE_NAME: str = "og_bff_session"
    SESSION_MAX_AGE_SECONDS: int = 60 * 60 * 8

    # OIDC (Keycloak). Пустой CLIENT_ID — login в проде недоступен, DEV работает через /dev-login.
    OIDC_AUTHORITY: str = ""
    OIDC_CLIENT_ID: str = ""
    OIDC_CLIENT_SECRET: str = ""
    OIDC_REDIRECT_URI: str = ""
    # offline_access — чтобы Keycloak стабильно отдавал refresh_token.
    OIDC_SCOPES: str = "openid profile email offline_access"

    AGENT_SHARED_TOKEN: str = ""
    APP_TIMEZONE: str = "Asia/Yekaterinburg"

    # Сколько часов незакрытая доставка ещё отдаётся в pending при register
    # и не авто-ack (webhook мог не дойти — агент заберёт на следующем register).
    PENDING_DELIVERY_TTL_HOURS: int = 24
    # Окно «ещё на экране»: в fan-out не плодить вторую доставку тому же агенту.
    OPEN_DELIVERY_TTL_SECONDS: int = 300
    # Таймаут HTTP POST webhook на агент (LAN: 3 с достаточно).
    AGENT_WEBHOOK_TIMEOUT_SECONDS: float = 3.0
    # Сколько webhook слать одновременно при fan-out.
    AGENT_WEBHOOK_CONCURRENCY: int = 100
    # Не пушить webhook, если last_seen_at старше N секунд (доставка останется pending).
    AGENT_ONLINE_GRACE_SECONDS: int = 900
    # Интервал серверного прогона расписания.
    SCHEDULE_TICK_INTERVAL_SECONDS: int = 60
    # Удалять строки notification_deliveries старше N дней (раз в сутки).
    DELIVERY_RETENTION_DAYS: int = 2

    CERT_PATH: str = ""

    HR_API_URL: str = ""


settings = Settings()  # type: ignore[call-arg]


def get_database_schema() -> str:
    """Вернуть имя схемы базы данных."""
    return settings.POSTGRES_DB_SCHEMA
