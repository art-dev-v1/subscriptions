import asyncio
import logging

from aiogram import Bot

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.core.uow import UnitOfWork

logger = logging.getLogger(__name__)


async def notify_expiring() -> None:
    """Напоминает о скором окончании подписки и ставит флаг notified.

    Запускается кроном. Флаг в таблице не даёт написать одному и тому же
    человеку повторно: выборка берёт только notified = false.
    """
    settings = get_settings()
    bot = Bot(settings.bot_token)
    try:
        async with UnitOfWork() as uow:
            subscriptions = await uow.subscriptions.get_expiring_subscriptions(
                settings.expiring_notice_hours
            )
            for subscription in subscriptions:
                try:
                    await bot.send_message(
                        subscription.user_id,
                        'Подписка на канал скоро закончится. '
                        'Продлите её, чтобы не потерять доступ.',
                    )
                except Exception:
                    logger.exception(
                        'Не удалось отправить напоминание %s', subscription.user_id
                    )
                    continue
                await uow.subscriptions.mark_notified(subscription.user_id)
            logger.info('Напоминаний отправлено: %s', len(subscriptions))
    finally:
        await bot.session.close()


if __name__ == '__main__':
    setup_logging()
    asyncio.run(notify_expiring())
