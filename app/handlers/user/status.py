from datetime import UTC, datetime

from aiogram import Router
from aiogram.filters import StateFilter
from aiogram.types import CallbackQuery

from app.core.uow import UnitOfWork
from app.keyboards.callbacks import UserMenuCallback, UserStatusCallback
from app.keyboards.user import user_back_keyboard, user_menu_keyboard
from app.repositories.subscriptions import as_utc

router = Router(name='user_status')


def format_left(expires_at: datetime) -> str:
    """Остаток подписки: дни, если их больше суток, иначе часы."""
    left = as_utc(expires_at) - datetime.now(UTC)
    if left.days >= 1:
        return f'{left.days} дн.'
    hours = max(int(left.total_seconds() // 3600), 1)
    return f'{hours} ч.'


@router.callback_query(UserStatusCallback.filter(), StateFilter(None))
async def on_status(callback: CallbackQuery, uow: UnitOfWork) -> None:
    """Показывает, есть ли подписка и сколько ей осталось."""
    subscription = await uow.subscriptions.get_subscription(callback.from_user.id)
    if subscription is None:
        text = 'Подписки нет.'
    elif as_utc(subscription.expires_at) <= datetime.now(UTC):
        text = 'Подписка истекла.'
    else:
        text = f'Подписка активна. Осталось: {format_left(subscription.expires_at)}'

    await callback.message.edit_text(text, reply_markup=user_back_keyboard())
    await callback.answer()


@router.callback_query(UserMenuCallback.filter(), StateFilter(None))
async def on_user_menu(callback: CallbackQuery, uow: UnitOfWork) -> None:
    """Возвращает в главное меню пользователя."""
    subscription = await uow.subscriptions.get_subscription(callback.from_user.id)
    await callback.message.edit_text(
        'Меню:',
        reply_markup=user_menu_keyboard(subscription is not None),
    )
    await callback.answer()
