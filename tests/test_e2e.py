from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from aiogram import Bot, Dispatcher
from aiogram.types import (
    CallbackQuery,
    Chat,
    Message,
    PreCheckoutQuery,
    SuccessfulPayment,
    Update,
)

from app.core.uow import UnitOfWork
from app.repositories.payments import FAILED, PAID, PENDING
from app.repositories.subscriptions import as_utc
from main import build_dispatcher
from tests.fakes import FakeSession, make_message, make_update_message, make_user

ADMIN_ID = 1
USER_ID = 10


@pytest.fixture
def e2e_dispatcher() -> Iterator[Dispatcher]:
    """Диспетчер, собранный как в проде: все middleware и все роутеры."""
    dispatcher = build_dispatcher()
    yield dispatcher
    # Роутеры — модульные синглтоны: без сброса следующий build_dispatcher упадёт.
    for router in dispatcher.sub_routers:
        router._parent_router = None
    dispatcher.sub_routers.clear()


@pytest.fixture(autouse=True)
def slow_throttling(monkeypatch: pytest.MonkeyPatch) -> None:
    """Отключает троттлинг в e2e-тестах.

    События в тесте идут без пауз, а ThrottlingMiddleware режет всё чаще 0.5 с.
    Сам троттлинг проверяется отдельным тестом ниже.
    """
    monkeypatch.setattr(
        'app.middlewares.throttling.ThrottlingMiddleware.__init__',
        lambda self, rate=0.0: setattr(self, '_rate', 0.0)
        or setattr(self, '_last_call', {}),
    )


async def _send(
    dispatcher: Dispatcher,
    bot: Bot,
    text: str,
    user_id: int = USER_ID,
    chat_type: str = 'private',
) -> None:
    """Прогоняет текстовое сообщение через полный диспетчер."""
    message = Message(
        message_id=1,
        date=datetime.now(UTC),
        chat=Chat(id=user_id, type=chat_type),
        from_user=make_user(user_id),
        text=text,
    )
    await dispatcher.feed_update(bot, make_update_message(message))


async def _press(
    dispatcher: Dispatcher, bot: Bot, data: str, user_id: int = USER_ID
) -> None:
    """Прогоняет нажатие кнопки через полный диспетчер."""
    callback = CallbackQuery(
        id='1',
        from_user=make_user(user_id),
        chat_instance='1',
        data=data,
        message=make_message('меню', user_id=user_id),
    )
    await dispatcher.feed_update(bot, Update(update_id=2, callback_query=callback))


def _paid_message(payload: str, charge_id: str = 'charge-1') -> Message:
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


async def test_full_purchase_flow(
    e2e_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Полный путь: админ создаёт тариф, пользователь покупает и получает доступ."""
    await _press(e2e_dispatcher, bot, 'admin_plan_add', user_id=ADMIN_ID)
    await _send(e2e_dispatcher, bot, 'Месяц', user_id=ADMIN_ID)
    await _send(e2e_dispatcher, bot, '100', user_id=ADMIN_ID)
    await _send(e2e_dispatcher, bot, '30', user_id=ADMIN_ID)

    async with UnitOfWork() as uow:
        plans = await uow.plans.get_plans()
    assert len(plans) == 1
    plan_id = plans[0].id

    await _send(e2e_dispatcher, bot, '/start')
    await _press(e2e_dispatcher, bot, 'user_buy')
    await _press(e2e_dispatcher, bot, f'user_plan:{plan_id}')

    async with UnitOfWork() as uow:
        payments = await uow.payments.get_user_payments(USER_ID)
    assert len(payments) == 1
    payment_id = payments[0].id

    await e2e_dispatcher.feed_update(
        bot, make_update_message(_paid_message(str(payment_id)))
    )

    async with UnitOfWork() as uow:
        subscription = await uow.subscriptions.get_subscription(USER_ID)
        payment = await uow.payments.get_payment(payment_id)

    assert subscription is not None
    assert as_utc(subscription.expires_at) > datetime.now(UTC) + timedelta(days=29)
    assert payment is not None
    assert payment.status == PAID
    assert len(fake_session.methods('CreateChatInviteLink')) == 1


async def test_user_is_saved_by_middleware(
    e2e_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """UserSyncMiddleware пишет пользователя в справочник."""
    await _send(e2e_dispatcher, bot, '/start')

    async with UnitOfWork() as uow:
        user = await uow.users.get_user(USER_ID)

    assert user is not None
    assert user.username == 'art'


async def test_channel_message_ignored(
    e2e_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Сообщение из канала отбрасывается PrivateOnlyMiddleware."""
    await _send(e2e_dispatcher, bot, '/start', chat_type='channel')

    assert fake_session.methods('SendMessage') == []


async def test_throttling_blocks_second_press(
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Второе нажатие подряд блокируется троттлингом.

    Фикстура slow_throttling отключает лимит для остальных тестов, здесь он
    возвращается на место до сборки диспетчера.
    """
    monkeypatch.setattr(
        'app.middlewares.throttling.ThrottlingMiddleware.__init__',
        lambda self, rate=0.5: setattr(self, '_rate', 0.5)
        or setattr(self, '_last_call', {}),
    )
    dispatcher = build_dispatcher()
    try:
        await _press(dispatcher, bot, 'user_status')
        await _press(dispatcher, bot, 'user_status')
    finally:
        for router in dispatcher.sub_routers:
            router._parent_router = None
        dispatcher.sub_routers.clear()

    answered = fake_session.methods('AnswerCallbackQuery')
    assert any(item.text == 'Слишком часто' for item in answered)


async def test_admin_and_user_isolated(
    e2e_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Пользователь не получает админское меню, админ — получает."""
    await _press(e2e_dispatcher, bot, 'admin_menu', user_id=USER_ID)
    assert fake_session.methods('EditMessageText') == []

    await _press(e2e_dispatcher, bot, 'admin_menu', user_id=ADMIN_ID)
    assert fake_session.methods('EditMessageText')[0].text == 'Меню администратора:'


async def test_renewal_extends_existing_subscription(
    e2e_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Повторная покупка прибавляет срок к действующей подписке."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)
        await uow.subscriptions.extend_subscription(USER_ID, 30)
        first = await uow.subscriptions.get_subscription(USER_ID)
    assert first is not None
    first_expires = as_utc(first.expires_at)

    await _press(e2e_dispatcher, bot, f'user_plan:{plan.id}')

    async with UnitOfWork() as uow:
        payments = await uow.payments.get_user_payments(USER_ID)
    payment_id = payments[0].id

    await e2e_dispatcher.feed_update(
        bot, make_update_message(_paid_message(str(payment_id)))
    )

    async with UnitOfWork() as uow:
        renewed = await uow.subscriptions.get_subscription(USER_ID)

    assert renewed is not None
    assert as_utc(renewed.expires_at) == first_expires + timedelta(days=30)


async def test_pre_checkout_flow(
    e2e_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Pre-checkout подтверждается на полном диспетчере."""
    query = PreCheckoutQuery(
        id='1',
        from_user=make_user(USER_ID),
        currency='XTR',
        total_amount=100,
        invoice_payload='1',
    )

    await e2e_dispatcher.feed_update(
        bot, Update(update_id=3, pre_checkout_query=query)
    )

    answered = fake_session.methods('AnswerPreCheckoutQuery')
    assert len(answered) == 1
    assert answered[0].ok is True


async def test_admin_sees_subscriber_after_purchase(
    e2e_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """После оплаты пользователь появляется в списке подписчиков."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)
        payment_id = await uow.payments.start_payment(USER_ID, plan.id, 100)

    await e2e_dispatcher.feed_update(
        bot, make_update_message(_paid_message(str(payment_id)))
    )

    await _press(e2e_dispatcher, bot, 'admin_subscribers', user_id=ADMIN_ID)

    text = fake_session.methods('EditMessageText')[-1].text
    assert 'Активные подписчики: 1' in text


async def test_admin_gets_payments_file_after_purchase(
    e2e_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """После оплаты платёж попадает в выгрузку."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)
        payment_id = await uow.payments.start_payment(USER_ID, plan.id, 100)

    await e2e_dispatcher.feed_update(
        bot, make_update_message(_paid_message(str(payment_id)))
    )

    await _press(e2e_dispatcher, bot, 'admin_payments', user_id=ADMIN_ID)

    documents = fake_session.methods('SendDocument')
    assert len(documents) == 1
    assert documents[0].document.filename == 'payments.xlsx'


async def test_deleted_plan_marks_payment_failed(
    e2e_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Удалённый до оплаты тариф даёт failed и не выдаёт доступ."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)
        payment_id = await uow.payments.start_payment(USER_ID, plan.id, 100)
        await uow.plans.delete_plan(plan.id)

    await e2e_dispatcher.feed_update(
        bot, make_update_message(_paid_message(str(payment_id)))
    )

    async with UnitOfWork() as uow:
        payment = await uow.payments.get_payment(payment_id)
        subscription = await uow.subscriptions.get_subscription(USER_ID)

    assert payment is not None
    assert payment.status == FAILED
    assert subscription is None
    assert fake_session.methods('CreateChatInviteLink') == []


async def test_status_after_purchase(
    e2e_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """После оплаты статус показывает активную подписку."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)
        payment_id = await uow.payments.start_payment(USER_ID, plan.id, 100)

    await e2e_dispatcher.feed_update(
        bot, make_update_message(_paid_message(str(payment_id)))
    )

    await _press(e2e_dispatcher, bot, 'user_status')

    text = fake_session.methods('EditMessageText')[-1].text
    assert text.startswith('Подписка активна. Осталось:')


async def test_pending_payment_not_paid_without_event(
    e2e_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Без события оплаты платёж остаётся pending и доступа нет."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)

    await _press(e2e_dispatcher, bot, f'user_plan:{plan.id}')

    async with UnitOfWork() as uow:
        payments = await uow.payments.get_user_payments(USER_ID)
        subscription = await uow.subscriptions.get_subscription(USER_ID)

    assert payments[0].status == PENDING
    assert subscription is None
