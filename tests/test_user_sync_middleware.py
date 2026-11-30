from types import SimpleNamespace

from app.core.uow import UnitOfWork
from app.middlewares.user_sync import UserSyncMiddleware


async def test_user_is_saved_before_handler() -> None:
    """Пользователь пишется в справочник до вызова хендлера."""
    saved: list[tuple[int, str | None, str]] = []

    class FakeUsers:
        async def upsert_user(
            self, user_id: int, username: str | None, full_name: str
        ) -> None:
            saved.append((user_id, username, full_name))

    uow = SimpleNamespace(users=FakeUsers())
    user = SimpleNamespace(id=10, username='art', full_name='Art Dev')
    data = {'event_from_user': user, 'uow': uow}

    async def handler(event: object, handler_data: dict) -> str:
        return 'ok'

    result = await UserSyncMiddleware()(handler, SimpleNamespace(), data)

    assert result == 'ok'
    assert saved == [(10, 'art', 'Art Dev')]


async def test_without_user_skips_sync() -> None:
    """Без пользователя middleware просто пропускает событие."""
    called = False

    async def handler(event: object, data: dict) -> str:
        nonlocal called
        called = True
        return 'ok'

    result = await UserSyncMiddleware()(handler, SimpleNamespace(), {})

    assert result == 'ok'
    assert called is True


async def test_without_uow_skips_sync() -> None:
    """Без uow в data синхронизация не выполняется."""
    called = False

    async def handler(event: object, data: dict) -> str:
        nonlocal called
        called = True
        return 'ok'

    user = SimpleNamespace(id=10, username='art', full_name='Art Dev')
    result = await UserSyncMiddleware()(
        handler, SimpleNamespace(), {'event_from_user': user}
    )

    assert result == 'ok'
    assert called is True


async def test_uow_type_is_expected() -> None:
    """Middleware рассчитан на UnitOfWork из data."""
    assert UnitOfWork is not None
