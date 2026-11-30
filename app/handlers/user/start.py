from aiogram import Router
from aiogram.filters import CommandStart, StateFilter
from aiogram.types import Message

from app.core.config import get_settings
from app.core.uow import UnitOfWork
from app.keyboards.user import user_menu_keyboard

router = Router(name='user_start')


@router.message(CommandStart(), StateFilter(None))
async def on_start(message: Message, uow: UnitOfWork) -> None:
    """Показывает приветствие и меню пользователя."""
    settings = get_settings()
    subscription = await uow.subscriptions.get_subscription(message.from_user.id)
    await message.answer(
        settings.start_message_text,
        reply_markup=user_menu_keyboard(subscription is not None),
    )
