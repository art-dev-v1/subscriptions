from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import BASE_DIR, Settings, get_settings


def test_settings_reads_required_fields() -> None:
    """Обязательные поля берутся из окружения."""
    settings = Settings(
        bot_token='token',
        admin_id=42,
        start_message_text='Привет',
        channel_id=-100,
    )

    assert settings.bot_token == 'token'
    assert settings.admin_id == 42
    assert settings.start_message_text == 'Привет'
    assert settings.channel_id == -100


def test_settings_defaults() -> None:
    """Необязательные поля получают значения по умолчанию."""
    settings = Settings(
        bot_token='token',
        admin_id=42,
        start_message_text='Привет',
        channel_id=-100,
    )

    assert settings.invite_link_ttl_hours == 1
    assert settings.expiring_notice_hours == 24
    assert settings.debug is False
    assert settings.database_path == BASE_DIR / 'data' / 'subscriptions.db'


def test_settings_missing_required_field_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """Без обязательной переменной настройки не создаются.

    Переменные окружения чистятся явно: conftest выставляет их для импорта
    приложения, и без очистки Settings молча подхватит их из окружения.
    """
    for name in ('BOT_TOKEN', 'ADMIN_ID', 'START_MESSAGE_TEXT', 'CHANNEL_ID'):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            admin_id=42,
            start_message_text='Привет',
            channel_id=-100,
        )


def test_database_url_points_to_sqlite_file(tmp_path: Path) -> None:
    """DSN собирается как async SQLite по пути из настроек."""
    settings = Settings(
        bot_token='token',
        admin_id=42,
        start_message_text='Привет',
        channel_id=-100,
        database_path=tmp_path / 'test.db',
    )

    assert settings.database_url == f'sqlite+aiosqlite:///{tmp_path / "test.db"}'


def test_get_settings_is_cached() -> None:
    """get_settings возвращает один и тот же экземпляр."""
    assert get_settings() is get_settings()
