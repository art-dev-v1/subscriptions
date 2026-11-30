import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.exceptions import TelegramRetryAfter
from aiogram.types import TelegramObject

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3


class RetryAfterMiddleware(BaseMiddleware):
    """Повторяет обработку события, если Telegram просит подождать."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                return await handler(event, data)
            except TelegramRetryAfter as error:
                if attempt == MAX_ATTEMPTS:
                    logger.warning('Повтор не удался после %s попыток', MAX_ATTEMPTS)
                    raise
                logger.info(
                    'Лимит Telegram, ждём %s с (попытка %s)',
                    error.retry_after,
                    attempt,
                )
                await asyncio.sleep(error.retry_after)
        return None
