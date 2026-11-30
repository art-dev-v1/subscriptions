import logging

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.types import CallbackQuery, LabeledPrice, Message, PreCheckoutQuery

from app.core.config import get_settings
from app.core.uow import UnitOfWork
from app.keyboards.callbacks import UserBuyCallback, UserPlanCallback
from app.keyboards.user import user_back_keyboard, user_plans_keyboard
from app.repositories.payments import FAILED

logger = logging.getLogger(__name__)

router = Router(name='user_buy')


@router.callback_query(UserBuyCallback.filter(), StateFilter(None))
async def on_buy(callback: CallbackQuery, uow: UnitOfWork) -> None:
    """Показывает тарифы для покупки или продления."""
    plans = await uow.plans.get_plans()
    if not plans:
        await callback.message.edit_text(
            'Тарифов пока нет.', reply_markup=user_back_keyboard()
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        'Выберите тариф:',
        reply_markup=user_plans_keyboard(plans),
    )
    await callback.answer()


@router.callback_query(UserPlanCallback.filter(), StateFilter(None))
async def on_plan(
    callback: CallbackQuery, callback_data: UserPlanCallback, bot: Bot, uow: UnitOfWork
) -> None:
    """Создаёт платёж в pending и выставляет счёт в звёздах."""
    plan = await uow.plans.get_plan(callback_data.id)
    if plan is None:
        await callback.answer('Тариф не найден', show_alert=True)
        return

    user = callback.from_user
    payment_id = await uow.payments.start_payment(
        user_id=user.id,
        plan_id=plan.id,
        amount=plan.cost,
    )

    await bot.send_invoice(
        chat_id=user.id,
        title=plan.title,
        description=f'Подписка на {plan.term} дн.',
        # Пустая строка — счёт в звёздах, платёжный провайдер не нужен.
        provider_token='',
        currency='XTR',
        prices=[LabeledPrice(label=plan.title, amount=plan.cost)],
        payload=str(payment_id),
    )
    await callback.answer()


@router.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery) -> None:
    """Подтверждает счёт: проверять нечего, платёж уже создан."""
    await query.answer(ok=True)


@router.message(F.successful_payment)
async def on_successful_payment(
    message: Message, bot: Bot, uow: UnitOfWork
) -> None:
    """Отмечает платёж оплаченным, продлевает подписку и выдаёт ссылку."""
    payment = message.successful_payment
    if payment is None:
        return

    try:
        payment_id = int(payment.invoice_payload)
    except ValueError:
        logger.warning('Некорректный payload: %s', payment.invoice_payload)
        return

    paid = await uow.payments.mark_paid(payment_id, payment.telegram_payment_charge_id)
    if not paid:
        logger.warning('Платёж %s не найден или уже обработан', payment_id)
        return

    row = await uow.payments.get_payment(payment_id)
    if row is None:
        return
    plan = await uow.plans.get_plan(row.plan_id)
    if plan is None:
        # Тариф удалили между счётом и оплатой: деньги списаны, продлить нечем.
        await uow.payments.set_status(payment_id, FAILED)
        await message.answer(
            'Тариф больше недоступен. Напишите администратору.'
        )
        return

    await uow.subscriptions.extend_subscription(message.from_user.id, plan.term)

    settings = get_settings()
    link = await bot.create_chat_invite_link(
        chat_id=settings.channel_id,
        member_limit=1,
        expire_date=int(
            (message.date.timestamp() + settings.invite_link_ttl_hours * 3600)
        ),
    )
    await message.answer(
        f'Оплата получена. Подписка продлена на {plan.term} дн.\n'
        f'Ссылка на канал: {link.invite_link}'
    )
