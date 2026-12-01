import asyncio
import logging

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.core.uow import UnitOfWork

logger = logging.getLogger(__name__)


async def cleanup_payments() -> None:
    """Чистит брошенные платежи.

    Запускается кроном. Сначала помечает pending старше pending_ttl_hours
    как expired, затем удаляет expired старше expired_retention_days.
    """
    settings = get_settings()
    async with UnitOfWork() as uow:
        expired = await uow.payments.expire_stale_pending(
            settings.pending_ttl_hours
        )
        deleted = await uow.payments.delete_expired(
            settings.expired_retention_days
        )
    logger.info('Помечено expired: %s, удалено: %s', expired, deleted)


if __name__ == '__main__':
    setup_logging()
    asyncio.run(cleanup_payments())
