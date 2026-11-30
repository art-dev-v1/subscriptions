from types import SimpleNamespace

from aiogram.types import CallbackQuery, Message

from app.middlewares.throttling import ThrottlingMiddleware


class FakeMessage(Message):
    """Настоящий Message без инициализации: запоминает ответы бота.

    Модели aiogram — pydantic с frozen-полями, поэтому атрибут ставится в обход
    валидации: нужен только isinstance-проверки в middleware.
    """

    def __init__(self) -> None:
        object.__setattr__(self, 'answers', [])

    async def answer(self, text: str, **kwargs: object) -> None:
        self.answers.append(text)


class FakeCallback(CallbackQuery):
    """Настоящий CallbackQuery без инициализации: запоминает ответы."""

    def __init__(self) -> None:
        object.__setattr__(self, 'answers', [])

    async def answer(self, text: str | None = None, **kwargs: object) -> None:
        self.answers.append(text or '')


async def _call(
    middleware: ThrottlingMiddleware, event: object, user_id: int
) -> bool:
    """Прогоняет middleware и сообщает, дошло ли событие до хендлера."""
    called = False

    async def handler(handler_event: object, data: dict) -> str:
        nonlocal called
        called = True
        return 'ok'

    data = {'event_from_user': SimpleNamespace(id=user_id)}
    await middleware(handler, event, data)
    return called


async def test_first_event_passes() -> None:
    """Первое событие пользователя проходит."""
    middleware = ThrottlingMiddleware(rate=0.5)

    assert await _call(middleware, FakeMessage(), 1) is True


async def test_second_event_blocked() -> None:
    """Повторное событие сразу после первого блокируется."""
    middleware = ThrottlingMiddleware(rate=0.5)
    await _call(middleware, FakeMessage(), 1)

    assert await _call(middleware, FakeMessage(), 1) is False


async def test_different_users_independent() -> None:
    """Лимит считается отдельно для каждого пользователя."""
    middleware = ThrottlingMiddleware(rate=0.5)
    await _call(middleware, FakeMessage(), 1)

    assert await _call(middleware, FakeMessage(), 2) is True


async def test_blocked_message_gets_notice() -> None:
    """Регрессия: заблокированное сообщение получает ответ «слишком часто»."""
    middleware = ThrottlingMiddleware(rate=0.5)
    await _call(middleware, FakeMessage(), 1)
    message = FakeMessage()

    await _call(middleware, message, 1)

    assert message.answers == ['Слишком часто, подождите.']


async def test_blocked_callback_gets_notice() -> None:
    """Регрессия: заблокированный callback получает короткий ответ."""
    middleware = ThrottlingMiddleware(rate=0.5)
    await _call(middleware, FakeCallback(), 1)
    callback = FakeCallback()

    await _call(middleware, callback, 1)

    assert callback.answers == ['Слишком часто']


async def test_event_without_user_passes() -> None:
    """Событие без пользователя не ограничивается."""
    middleware = ThrottlingMiddleware(rate=0.5)
    called = False

    async def handler(event: object, data: dict) -> str:
        nonlocal called
        called = True
        return 'ok'

    await middleware(handler, FakeMessage(), {})

    assert called is True


async def test_passes_after_rate_window() -> None:
    """После окна ожидания событие снова проходит."""
    middleware = ThrottlingMiddleware(rate=0.0)
    await _call(middleware, FakeMessage(), 1)

    assert await _call(middleware, FakeMessage(), 1) is True
