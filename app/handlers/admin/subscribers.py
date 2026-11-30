from datetime import UTC, datetime

from aiogram import Router
from aiogram.filters import StateFilter
from aiogram.types import CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.core.uow import UnitOfWork
from app.filters.is_admin import IsAdminFilter
from app.keyboards.admin import with_back
from app.keyboards.callbacks import AdminMenuCallback, AdminSubscribersCallback
from app.repositories.subscriptions import ActiveSubscriber, as_utc

router = Router(name='admin_subscribers')
router.message.filter(IsAdminFilter())
router.callback_query.filter(IsAdminFilter())


def format_left(expires_at: datetime) -> str:
    """Остаток подписки: дни, если их больше суток, иначе часы."""
    left = as_utc(expires_at) - datetime.now(UTC)
    if left.days >= 1:
        return f'{left.days} дн.'
    hours = max(int(left.total_seconds() // 3600), 1)
    return f'{hours} ч.'


def subscriber_line(index: int, subscriber: ActiveSubscriber) -> str:
    """Одна строка списка подписчиков."""
    name = subscriber.full_name
    if subscriber.username:
        name = f'{name} (@{subscriber.username})'
    return f'{index}. {name} — {format_left(subscriber.expires_at)}'


@router.callback_query(AdminSubscribersCallback.filter(), StateFilter(None))
async def on_subscribers(callback: CallbackQuery, uow: UnitOfWork) -> None:
    """Показывает список активных подписчиков с остатком срока."""
    subscribers = await uow.subscriptions.get_active_subscribers()
    if not subscribers:
        text = 'Активных подписчиков нет.'
    else:
        lines = [subscriber_line(i, s) for i, s in enumerate(subscribers, start=1)]
        text = f'Активные подписчики: {len(subscribers)}\n\n' + '\n'.join(lines)

    await callback.message.edit_text(
        text,
        reply_markup=with_back(InlineKeyboardBuilder(), AdminMenuCallback()),
    )
    await callback.answer()
