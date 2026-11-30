import asyncio
import logging

from aiogram import Bot, Dispatcher

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.handlers.admin import menu as admin_menu
from app.handlers.admin import payments as admin_payments
from app.handlers.admin import plans as admin_plans
from app.handlers.admin import subscribers as admin_subscribers
from app.handlers.user import buy, start, status
from app.middlewares.private_only import PrivateOnlyMiddleware
from app.middlewares.retry_after import RetryAfterMiddleware
from app.middlewares.throttling import ThrottlingMiddleware
from app.middlewares.uow import UnitOfWorkMiddleware
from app.middlewares.user_sync import UserSyncMiddleware

logger = logging.getLogger(__name__)


def build_dispatcher() -> Dispatcher:
    """Собирает диспетчер с middleware и роутерами."""
    dp = Dispatcher()

    # Порядок важен: UserSync берёт uow из data, поэтому идёт после UnitOfWork.
    for observer in (dp.message, dp.callback_query, dp.pre_checkout_query):
        observer.middleware(UnitOfWorkMiddleware())
        observer.middleware(UserSyncMiddleware())
        observer.middleware(PrivateOnlyMiddleware())
        observer.middleware(ThrottlingMiddleware())
        observer.middleware(RetryAfterMiddleware())

    dp.include_router(admin_menu.router)
    dp.include_router(admin_plans.router)
    dp.include_router(admin_subscribers.router)
    dp.include_router(admin_payments.router)
    dp.include_router(start.router)
    dp.include_router(status.router)
    dp.include_router(buy.router)
    return dp


async def main() -> None:
    """Запускает бота в режиме polling."""
    setup_logging()
    settings = get_settings()

    bot = Bot(settings.bot_token)
    dp = build_dispatcher()
    logger.info('Бот запущен')
    await dp.start_polling(bot)


if __name__ == '__main__':
    asyncio.run(main())
