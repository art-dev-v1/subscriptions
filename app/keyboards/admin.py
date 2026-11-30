from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.keyboards.callbacks import (
    AdminMenuCallback,
    AdminPaymentsCallback,
    AdminPlanAddCallback,
    AdminPlanDeleteCallback,
    AdminPlanEditCallback,
    AdminPlanListCallback,
    AdminPlanRemoveCallback,
    AdminPlanViewCallback,
    AdminPlansCallback,
    AdminSubscribersCallback,
)
from app.tables.plans import Plan


def with_back(
    builder: InlineKeyboardBuilder, callback_data: object
) -> InlineKeyboardMarkup:
    """Добавляет к клавиатуре кнопку возврата на уровень выше."""
    builder.button(text='Назад', callback_data=callback_data)
    builder.adjust(1)
    return builder.as_markup()


def admin_menu_keyboard() -> InlineKeyboardMarkup:
    """Главное меню админа."""
    builder = InlineKeyboardBuilder()
    builder.button(text='Тарифы', callback_data=AdminPlansCallback())
    builder.button(text='Подписчики', callback_data=AdminSubscribersCallback())
    builder.button(text='Платежи', callback_data=AdminPaymentsCallback())
    builder.adjust(1)
    return builder.as_markup()


def admin_plans_keyboard() -> InlineKeyboardMarkup:
    """Меню раздела «Тарифы»."""
    builder = InlineKeyboardBuilder()
    builder.button(text='Список тарифов', callback_data=AdminPlanListCallback())
    builder.button(text='Добавить тариф', callback_data=AdminPlanAddCallback())
    builder.button(text='Удалить тариф', callback_data=AdminPlanDeleteCallback())
    return with_back(builder, AdminMenuCallback())


def admin_plan_list_keyboard(plans: list[Plan]) -> InlineKeyboardMarkup:
    """Список тарифов: кнопка на каждый открывает карточку."""
    builder = InlineKeyboardBuilder()
    for plan in plans:
        builder.button(
            text=plan.title,
            callback_data=AdminPlanViewCallback(id=plan.id),
        )
    return with_back(builder, AdminPlansCallback())


def admin_plan_card_keyboard(plan_id: int) -> InlineKeyboardMarkup:
    """Карточка тарифа: три поля на правку и возврат к списку."""
    builder = InlineKeyboardBuilder()
    builder.button(
        text='Название',
        callback_data=AdminPlanEditCallback(id=plan_id, field='title'),
    )
    builder.button(
        text='Стоимость',
        callback_data=AdminPlanEditCallback(id=plan_id, field='cost'),
    )
    builder.button(
        text='Период',
        callback_data=AdminPlanEditCallback(id=plan_id, field='term'),
    )
    return with_back(builder, AdminPlanListCallback())


def admin_plan_delete_keyboard(plans: list[Plan]) -> InlineKeyboardMarkup:
    """Список тарифов для удаления."""
    builder = InlineKeyboardBuilder()
    for plan in plans:
        builder.button(
            text=plan.title,
            callback_data=AdminPlanRemoveCallback(id=plan.id),
        )
    return with_back(builder, AdminPlansCallback())


def admin_plan_added_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура после добавления тарифа."""
    builder = InlineKeyboardBuilder()
    builder.button(text='Добавить ещё', callback_data=AdminPlanAddCallback())
    return with_back(builder, AdminPlanListCallback())
