from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from app.core.uow import UnitOfWork


class UserSyncMiddleware(BaseMiddleware):
    """Пишет пользователя в справочник users до обработки события.

    Имена нужны только админской аналитике, поэтому обновляются здесь, а не
    в каждом хендлере. Работает после UnitOfWorkMiddleware: берёт готовый uow
    из data, чтобы коммит был общий с обработчиком.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get('event_from_user')
        uow: UnitOfWork | None = data.get('uow')
        if user is None or uow is None:
            return await handler(event, data)

        await uow.users.upsert_user(
            user_id=user.id,
            username=user.username,
            full_name=user.full_name,
        )
        return await handler(event, data)
