import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.enums import ChatType
from aiogram.types import TelegramObject

logger = logging.getLogger(__name__)


class PrivateOnlyMiddleware(BaseMiddleware):
    """Пропускает события только из приватного чата.

    Бот обязан быть админом канала, чтобы выдавать и отзывать доступ, поэтому
    все события из канала и групп отбрасываются: иначе бот реагировал бы на
    собственные сообщения и на команды посторонних в канале.

    События без чата (pre_checkout_query) пропускаются: у них нет event_chat,
    а без подтверждения счёта оплата не пройдёт.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        chat = data.get('event_chat')
        if chat is not None and chat.type != ChatType.PRIVATE:
            logger.debug(
                'Событие из чата %s отброшено: не приватный чат',
                getattr(chat, 'id', None),
            )
            return None
        return await handler(event, data)
