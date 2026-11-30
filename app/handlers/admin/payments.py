from aiogram import Router
from aiogram.filters import StateFilter
from aiogram.types import BufferedInputFile, CallbackQuery

from app.core.uow import UnitOfWork
from app.filters.is_admin import IsAdminFilter
from app.keyboards.callbacks import AdminPaymentsCallback
from app.services.payments_export import build_payments_xlsx

router = Router(name='admin_payments')
router.message.filter(IsAdminFilter())
router.callback_query.filter(IsAdminFilter())


@router.callback_query(AdminPaymentsCallback.filter(), StateFilter(None))
async def on_payments(callback: CallbackQuery, uow: UnitOfWork) -> None:
    """Отправляет xlsx с платежами.

    Файл нельзя отредактировать в существующее сообщение, поэтому здесь
    единственное место в админке, где бот шлёт новое сообщение.
    """
    rows = await uow.payments.get_payment_rows()
    if not rows:
        await callback.answer('Платежей пока нет', show_alert=True)
        return

    buffer = build_payments_xlsx(rows)
    document = BufferedInputFile(buffer.read(), filename='payments.xlsx')
    await callback.message.answer_document(document)
    await callback.answer()
