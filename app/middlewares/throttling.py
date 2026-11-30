import time
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject


class ThrottlingMiddleware(BaseMiddleware):
    """Ограничивает частоту событий от одного пользователя."""

    def __init__(self, rate: float = 0.5) -> None:
        self._rate = rate
        self._last_call: dict[int, float] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get('event_from_user')
        if user is None:
            return await handler(event, data)

        now = time.monotonic()
        last = self._last_call.get(user.id, 0.0)
        if now - last < self._rate:
            if isinstance(event, CallbackQuery):
                await event.answer('Слишком часто')
            elif isinstance(event, Message):
                await event.answer('Слишком часто, подождите.')
            return None

        self._last_call[user.id] = now
        return await handler(event, data)
