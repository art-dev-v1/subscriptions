from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Настройки приложения, читаются из окружения и .env."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        env_file_encoding='utf-8',
        extra='ignore',
    )

    bot_token: str
    admin_id: int
    start_message_text: str

    # Канал, доступ в который продаётся. Бот обязан быть в нём админом.
    channel_id: int
    # Сколько часов живёт одноразовая ссылка-приглашение.
    invite_link_ttl_hours: int = 1
    # За сколько часов до конца подписки скрипт напоминает пользователю.
    expiring_notice_hours: int = 24
    # Через сколько часов брошенный pending-платёж считается истёкшим.
    pending_ttl_hours: int = 24
    # Через сколько дней после истечения платёж удаляется из базы.
    expired_retention_days: int = 30

    database_path: Path = BASE_DIR / 'data' / 'subscriptions.db'
    debug: bool = False

    @property
    def database_url(self) -> str:
        """DSN для SQLAlchemy поверх файла SQLite."""
        return f'sqlite+aiosqlite:///{self.database_path}'


@lru_cache
def get_settings() -> Settings:
    """Возвращает единственный экземпляр настроек."""
    return Settings()
