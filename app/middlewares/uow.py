from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from app.core.uow import UnitOfWork


class UnitOfWorkMiddleware(BaseMiddleware):
    """Открывает UnitOfWork на обработку события и кладёт его в data."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with UnitOfWork() as uow:
            data['uow'] = uow
            return await handler(event, data)
