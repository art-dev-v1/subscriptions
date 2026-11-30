from types import SimpleNamespace

from aiogram.enums import ChatType

from app.middlewares.private_only import PrivateOnlyMiddleware


async def _call(middleware: PrivateOnlyMiddleware, data: dict) -> tuple[bool, object]:
    """Прогоняет middleware и сообщает, дошло ли событие до хендлера."""
    called = False

    async def handler(event: object, handler_data: dict) -> str:
        nonlocal called
        called = True
        return 'ok'

    result = await middleware(handler, SimpleNamespace(), data)
    return called, result


async def test_private_chat_passes() -> None:
    """Приватный чат пропускается."""
    chat = SimpleNamespace(id=1, type=ChatType.PRIVATE)

    called, result = await _call(PrivateOnlyMiddleware(), {'event_chat': chat})

    assert called is True
    assert result == 'ok'


async def test_channel_rejected() -> None:
    """Событие из канала отбрасывается."""
    chat = SimpleNamespace(id=-100, type=ChatType.CHANNEL)

    called, result = await _call(PrivateOnlyMiddleware(), {'event_chat': chat})

    assert called is False
    assert result is None


async def test_group_rejected() -> None:
    """Событие из группы отбрасывается."""
    chat = SimpleNamespace(id=-100, type=ChatType.GROUP)

    called, _ = await _call(PrivateOnlyMiddleware(), {'event_chat': chat})

    assert called is False


async def test_missing_chat_passes() -> None:
    """Событие без чата пропускается: у pre_checkout_query нет event_chat."""
    called, result = await _call(PrivateOnlyMiddleware(), {})

    assert called is True
    assert result == 'ok'
