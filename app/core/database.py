from collections.abc import AsyncIterator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Возвращает единственный движок SQLAlchemy."""
    global _engine
    if _engine is None:
        settings = get_settings()
        settings.database_path.parent.mkdir(parents=True, exist_ok=True)
        _engine = create_async_engine(
            settings.database_url,
            echo=settings.debug,
            connect_args={'timeout': 30},
        )
        event.listen(_engine.sync_engine, 'connect', _enable_foreign_keys)
    return _engine


def _enable_foreign_keys(dbapi_connection: object, _record: object) -> None:
    """Включает внешние ключи и WAL: в SQLite первое по умолчанию выключено."""
    cursor = dbapi_connection.cursor()
    cursor.execute('PRAGMA foreign_keys=ON')
    cursor.execute('PRAGMA journal_mode=WAL')
    cursor.close()


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Возвращает фабрику сессий."""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            get_engine(), expire_on_commit=False, autoflush=False
        )
    return _session_factory


async def get_session() -> AsyncIterator[AsyncSession]:
    """Отдаёт сессию без транзакции — для чтения."""
    async with get_session_factory()() as session:
        yield session
