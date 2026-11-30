from aiogram.filters import BaseFilter
from aiogram.types import TelegramObject

from app.core.config import get_settings


class IsAdminFilter(BaseFilter):
    """Пропускает только админа из настроек."""

    async def __call__(self, event: TelegramObject) -> bool:
        user = getattr(event, 'from_user', None)
        if user is None:
            return False
        return user.id == get_settings().admin_id
