from aiogram import Router
from aiogram.filters import StateFilter
from aiogram.types import CallbackQuery

from app.filters.is_admin import IsAdminFilter
from app.keyboards.admin import admin_menu_keyboard, admin_plans_keyboard
from app.keyboards.callbacks import AdminMenuCallback, AdminPlansCallback

router = Router(name='admin_menu')
router.message.filter(IsAdminFilter())
router.callback_query.filter(IsAdminFilter())


@router.callback_query(AdminMenuCallback.filter(), StateFilter(None))
async def on_admin_menu(callback: CallbackQuery) -> None:
    """Показывает главное меню админа."""
    await callback.message.edit_text(
        'Меню администратора:',
        reply_markup=admin_menu_keyboard(),
    )
    await callback.answer()


@router.callback_query(AdminPlansCallback.filter(), StateFilter(None))
async def on_plans_menu(callback: CallbackQuery) -> None:
    """Показывает меню раздела «Тарифы»."""
    await callback.message.edit_text(
        'Тарифы:',
        reply_markup=admin_plans_keyboard(),
    )
    await callback.answer()
