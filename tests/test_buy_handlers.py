from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from aiogram import Bot, Dispatcher
from aiogram.types import CallbackQuery, Message, PreCheckoutQuery, SuccessfulPayment, Update

from app.core.uow import UnitOfWork
from app.handlers.user import buy as buy_handler
from app.middlewares.uow import UnitOfWorkMiddleware
from app.repositories.payments import FAILED, PAID, PENDING
from app.repositories.subscriptions import as_utc
from tests.fakes import FakeSession, make_message, make_update_message, make_user


@pytest.fixture
def buy_dispatcher() -> Iterator[Dispatcher]:
    """Диспетчер с роутером покупки и настоящим UnitOfWork."""
    dispatcher = Dispatcher()
    for observer in (
        dispatcher.message,
        dispatcher.callback_query,
        dispatcher.pre_checkout_query,
    ):
        observer.middleware(UnitOfWorkMiddleware())

    routers = (buy_handler.router,)
    for router in routers:
        dispatcher.include_router(router)
    yield dispatcher
    for router in routers:
        router._parent_router = None
    dispatcher.sub_routers.clear()


def _callback(data: str, user_id: int = 10) -> CallbackQuery:
    """Нажатие кнопки покупки."""
    return CallbackQuery(
        id='1',
        from_user=make_user(user_id),
        chat_instance='1',
        data=data,
        message=make_message('меню', user_id=user_id),
    )


async def _press(
    dispatcher: Dispatcher, bot: Bot, data: str, user_id: int = 10
) -> None:
    """Прогоняет нажатие кнопки через диспетчер."""
    await dispatcher.feed_update(
        bot, Update(update_id=2, callback_query=_callback(data, user_id))
    )


def _successful_payment(payload: str, charge_id: str = 'charge-1') -> Message:
    """Сообщение об успешной оплате."""
    return make_message(
        '',
        successful_payment=SuccessfulPayment(
            currency='XTR',
            total_amount=100,
            invoice_payload=payload,
            telegram_payment_charge_id=charge_id,
            provider_payment_charge_id='provider-1',
        ),
    )


async def test_buy_without_plans(
    buy_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Без тарифов бот сообщает об этом."""
    await _press(buy_dispatcher, bot, 'user_buy')

    assert fake_session.methods('EditMessageText')[0].text == 'Тарифов пока нет.'


async def test_buy_lists_plans(
    buy_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """С тарифами показывается список."""
    async with UnitOfWork() as uow:
        await uow.plans.add_plan('Месяц', 100, 30)

    await _press(buy_dispatcher, bot, 'user_buy')

    edited = fake_session.methods('EditMessageText')[0]
    assert edited.text == 'Выберите тариф:'
    texts = [
        button.text for row in edited.reply_markup.inline_keyboard for button in row
    ]
    assert 'Месяц — 100 звёзд' in texts


async def test_plan_choice_sends_invoice(
    buy_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Выбор тарифа выставляет счёт в звёздах."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)

    await _press(buy_dispatcher, bot, f'user_plan:{plan.id}')

    invoices = fake_session.methods('SendInvoice')
    assert len(invoices) == 1
    assert invoices[0].currency == 'XTR'
    assert invoices[0].provider_token == ''
    assert invoices[0].prices[0].amount == 100


async def test_plan_choice_creates_pending_payment(
    buy_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Перед счётом создаётся платёж в pending."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)

    await _press(buy_dispatcher, bot, f'user_plan:{plan.id}')

    async with UnitOfWork() as uow:
        payments = await uow.payments.get_user_payments(10)

    assert len(payments) == 1
    assert payments[0].status == PENDING


async def test_plan_choice_unknown_plan(
    buy_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Несуществующий тариф даёт алерт и не выставляет счёт."""
    await _press(buy_dispatcher, bot, 'user_plan:999')

    assert fake_session.methods('SendInvoice') == []
    assert fake_session.methods('AnswerCallbackQuery')[0].text == 'Тариф не найден'


async def test_pre_checkout_always_ok(
    buy_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Pre-checkout подтверждается без проверок."""
    query = PreCheckoutQuery(
        id='1',
        from_user=make_user(10),
        currency='XTR',
        total_amount=100,
        invoice_payload='1',
    )

    await buy_dispatcher.feed_update(
        bot, Update(update_id=3, pre_checkout_query=query)
    )

    answered = fake_session.methods('AnswerPreCheckoutQuery')
    assert len(answered) == 1
    assert answered[0].ok is True


async def test_successful_payment_extends_subscription(
    buy_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Оплата продлевает подписку на срок тарифа."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)
        payment_id = await uow.payments.start_payment(10, plan.id, 100)

    await buy_dispatcher.feed_update(
        bot, make_update_message(_successful_payment(str(payment_id)))
    )

    async with UnitOfWork() as uow:
        subscription = await uow.subscriptions.get_subscription(10)

    assert subscription is not None
    assert as_utc(subscription.expires_at) > datetime.now(UTC) + timedelta(days=29)


async def test_successful_payment_marks_paid(
    buy_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Оплата переводит платёж в paid и пишет charge_id."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)
        payment_id = await uow.payments.start_payment(10, plan.id, 100)

    await buy_dispatcher.feed_update(
        bot, make_update_message(_successful_payment(str(payment_id), 'charge-42'))
    )

    async with UnitOfWork() as uow:
        payment = await uow.payments.get_payment(payment_id)

    assert payment is not None
    assert payment.status == PAID
    assert payment.charge_id == 'charge-42'


async def test_successful_payment_sends_invite_link(
    buy_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """После оплаты бот присылает ссылку на канал."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)
        payment_id = await uow.payments.start_payment(10, plan.id, 100)

    await buy_dispatcher.feed_update(
        bot, make_update_message(_successful_payment(str(payment_id)))
    )

    links = fake_session.methods('CreateChatInviteLink')
    assert len(links) == 1
    assert links[0].member_limit == 1

    sent = fake_session.methods('SendMessage')
    assert 'Оплата получена' in sent[-1].text


async def test_successful_payment_is_idempotent(
    buy_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Повторное событие оплаты не продлевает подписку дважды."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)
        payment_id = await uow.payments.start_payment(10, plan.id, 100)

    message = _successful_payment(str(payment_id))
    await buy_dispatcher.feed_update(bot, make_update_message(message))

    async with UnitOfWork() as uow:
        first = await uow.subscriptions.get_subscription(10)
    assert first is not None
    first_expires = first.expires_at

    await buy_dispatcher.feed_update(bot, make_update_message(message))

    async with UnitOfWork() as uow:
        second = await uow.subscriptions.get_subscription(10)

    assert second is not None
    assert second.expires_at == first_expires


async def test_successful_payment_bad_payload(
    buy_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Некорректный payload игнорируется без падения."""
    await buy_dispatcher.feed_update(
        bot, make_update_message(_successful_payment('не-число'))
    )

    assert fake_session.methods('CreateChatInviteLink') == []


async def test_successful_payment_unknown_payment(
    buy_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Неизвестный платёж не выдаёт ссылку."""
    await buy_dispatcher.feed_update(
        bot, make_update_message(_successful_payment('999'))
    )

    assert fake_session.methods('CreateChatInviteLink') == []


async def test_successful_payment_deleted_plan(
    buy_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Если тариф удалили до оплаты, платёж помечается failed."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)
        payment_id = await uow.payments.start_payment(10, plan.id, 100)
        await uow.plans.delete_plan(plan.id)

    await buy_dispatcher.feed_update(
        bot, make_update_message(_successful_payment(str(payment_id)))
    )

    async with UnitOfWork() as uow:
        payment = await uow.payments.get_payment(payment_id)

    assert payment is not None
    assert payment.status == FAILED
    assert fake_session.methods('CreateChatInviteLink') == []
