from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.keyboards.callbacks import (
    UserBuyCallback,
    UserMenuCallback,
    UserPlanCallback,
    UserStatusCallback,
)
from app.tables.plans import Plan


def user_menu_keyboard(has_subscription: bool) -> InlineKeyboardMarkup:
    """Главное меню пользователя: статус и покупка либо продление."""
    builder = InlineKeyboardBuilder()
    builder.button(text='Статус', callback_data=UserStatusCallback())
    builder.button(
        text='Продлить подписку' if has_subscription else 'Купить подписку',
        callback_data=UserBuyCallback(),
    )
    builder.adjust(1)
    return builder.as_markup()


def user_plans_keyboard(plans: list[Plan]) -> InlineKeyboardMarkup:
    """Список тарифов для покупки."""
    builder = InlineKeyboardBuilder()
    for plan in plans:
        builder.button(
            text=f'{plan.title} — {plan.cost} звёзд',
            callback_data=UserPlanCallback(id=plan.id),
        )
    builder.button(text='Назад', callback_data=UserMenuCallback())
    builder.adjust(1)
    return builder.as_markup()


def user_back_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура с единственной кнопкой возврата в меню."""
    builder = InlineKeyboardBuilder()
    builder.button(text='Назад', callback_data=UserMenuCallback())
    builder.adjust(1)
    return builder.as_markup()
