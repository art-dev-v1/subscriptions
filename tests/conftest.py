import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from aiogram import Bot
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Настройки читаются при импорте приложения, поэтому окружение выставляется
# до первого импорта app.*: иначе Settings упадёт на отсутствии BOT_TOKEN.
os.environ.setdefault('BOT_TOKEN', '123456789:AA-test-token')
os.environ.setdefault('ADMIN_ID', '1')
os.environ.setdefault('START_MESSAGE_TEXT', 'Добро пожаловать!')
os.environ.setdefault('CHANNEL_ID', '-1001234567890')

from app.core import database  # noqa: E402
from app.tables.base import Base  # noqa: E402
from app.tables.payments import Payment  # noqa: E402,F401
from app.tables.plans import Plan  # noqa: E402,F401
from app.tables.subscriptions import Subscription  # noqa: E402,F401
from app.tables.users import User  # noqa: E402,F401
from tests.fakes import FakeSession  # noqa: E402


@pytest_asyncio.fixture
async def session(tmp_path: Path) -> AsyncIterator[AsyncSession]:
    """Сессия на чистой in-memory базе со всеми таблицами."""
    engine = create_async_engine('sqlite+aiosqlite:///:memory:')
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    async with factory() as db_session:
        yield db_session

    await engine.dispose()


@pytest_asyncio.fixture
async def app_database(tmp_path: Path) -> AsyncIterator[None]:
    """Подменяет базу приложения на временный файл.

    UnitOfWork берёт фабрику сессий из app.core.database, поэтому интеграционные
    тесты хендлеров работают через настоящий UnitOfWork, но на своей базе.
    """
    engine = create_async_engine(f'sqlite+aiosqlite:///{tmp_path / "app.db"}')
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    previous_engine = database._engine
    previous_factory = database._session_factory
    database._engine = engine
    database._session_factory = factory
    try:
        yield
    finally:
        database._engine = previous_engine
        database._session_factory = previous_factory
        await engine.dispose()


@pytest.fixture
def admin_id() -> int:
    """id админа из тестового окружения."""
    return 1


@pytest.fixture
def fake_session() -> FakeSession:
    """Сессия бота без сети: запоминает отправленные методы."""
    return FakeSession()


@pytest_asyncio.fixture
async def bot(fake_session: FakeSession) -> AsyncIterator[Bot]:
    """Бот на фейковой сессии."""
    instance = Bot(token='123456789:AA-test-token', session=fake_session)
    yield instance
    await instance.session.close()
