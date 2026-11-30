from types import SimpleNamespace

import pytest
from aiogram.exceptions import TelegramRetryAfter

from app.middlewares.retry_after import MAX_ATTEMPTS, RetryAfterMiddleware


def _retry_after(seconds: int = 1) -> TelegramRetryAfter:
    """Ошибка лимита Telegram с заданным retry_after."""
    return TelegramRetryAfter(method=None, message='Too Many Requests', retry_after=seconds)


async def test_success_passes_through(monkeypatch: pytest.MonkeyPatch) -> None:
    """Успешный вызов не повторяется."""
    calls = 0

    async def handler(event: object, data: dict) -> str:
        nonlocal calls
        calls += 1
        return 'ok'

    result = await RetryAfterMiddleware()(handler, SimpleNamespace(), {})

    assert result == 'ok'
    assert calls == 1


async def test_retries_after_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """После TelegramRetryAfter обработка повторяется и в итоге проходит."""
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    monkeypatch.setattr('app.middlewares.retry_after.asyncio.sleep', fake_sleep)
    calls = 0

    async def handler(event: object, data: dict) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise _retry_after(3)
        return 'ok'

    result = await RetryAfterMiddleware()(handler, SimpleNamespace(), {})

    assert result == 'ok'
    assert calls == 2
    assert sleeps == [3]


async def test_raises_after_max_attempts(monkeypatch: pytest.MonkeyPatch) -> None:
    """После исчерпания попыток ошибка пробрасывается наружу."""
    async def fake_sleep(seconds: float) -> None:
        return None

    monkeypatch.setattr('app.middlewares.retry_after.asyncio.sleep', fake_sleep)
    calls = 0

    async def handler(event: object, data: dict) -> str:
        nonlocal calls
        calls += 1
        raise _retry_after(1)

    with pytest.raises(TelegramRetryAfter):
        await RetryAfterMiddleware()(handler, SimpleNamespace(), {})

    assert calls == MAX_ATTEMPTS


async def test_other_errors_not_retried() -> None:
    """Прочие исключения не перехватываются."""
    calls = 0

    async def handler(event: object, data: dict) -> str:
        nonlocal calls
        calls += 1
        raise ValueError('boom')

    with pytest.raises(ValueError):
        await RetryAfterMiddleware()(handler, SimpleNamespace(), {})

    assert calls == 1
