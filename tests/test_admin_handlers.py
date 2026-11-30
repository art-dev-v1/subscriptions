from collections.abc import Iterator

import pytest
from aiogram import Bot, Dispatcher
from aiogram.types import CallbackQuery, Update

from app.core.uow import UnitOfWork
from app.handlers.admin import menu as admin_menu
from app.handlers.admin import payments as admin_payments
from app.handlers.admin import plans as admin_plans
from app.handlers.admin import subscribers as admin_subscribers
from app.middlewares.uow import UnitOfWorkMiddleware
from tests.fakes import FakeSession, make_message, make_update_message, make_user

ADMIN_ID = 1


@pytest.fixture
def admin_dispatcher() -> Iterator[Dispatcher]:
    """Диспетчер с админскими роутерами и настоящим UnitOfWork."""
    dispatcher = Dispatcher()
    for observer in (dispatcher.message, dispatcher.callback_query):
        observer.middleware(UnitOfWorkMiddleware())

    routers = (
        admin_menu.router,
        admin_plans.router,
        admin_subscribers.router,
        admin_payments.router,
    )
    for router in routers:
        dispatcher.include_router(router)
    yield dispatcher
    for router in routers:
        router._parent_router = None
    dispatcher.sub_routers.clear()


def _callback(data: str, user_id: int = ADMIN_ID) -> CallbackQuery:
    """Нажатие кнопки в админском меню."""
    return CallbackQuery(
        id='1',
        from_user=make_user(user_id),
        chat_instance='1',
        data=data,
        message=make_message('админка', user_id=user_id),
    )


async def _press(
    dispatcher: Dispatcher, bot: Bot, data: str, user_id: int = ADMIN_ID
) -> None:
    """Прогоняет нажатие кнопки через диспетчер."""
    await dispatcher.feed_update(
        bot, Update(update_id=2, callback_query=_callback(data, user_id))
    )


async def _send(
    dispatcher: Dispatcher, bot: Bot, text: str, user_id: int = ADMIN_ID
) -> None:
    """Прогоняет текстовое сообщение через диспетчер."""
    await dispatcher.feed_update(
        bot, make_update_message(make_message(text, user_id=user_id))
    )


async def test_admin_menu_shows_sections(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Главное меню админа содержит три раздела."""
    await _press(admin_dispatcher, bot, 'admin_menu')

    edited = fake_session.methods('EditMessageText')
    assert edited[0].text == 'Меню администратора:'
    texts = [
        button.text
        for row in edited[0].reply_markup.inline_keyboard
        for button in row
    ]
    assert texts == ['Тарифы', 'Подписчики', 'Платежи']


async def test_non_admin_ignored(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Посторонний не получает админское меню."""
    await _press(admin_dispatcher, bot, 'admin_menu', user_id=999)

    assert fake_session.methods('EditMessageText') == []


async def test_plans_menu(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Меню тарифов открывается."""
    await _press(admin_dispatcher, bot, 'admin_plans')

    assert fake_session.methods('EditMessageText')[0].text == 'Тарифы:'


async def test_plan_list_empty(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Без тарифов список сообщает об этом."""
    await _press(admin_dispatcher, bot, 'admin_plan_list')

    assert fake_session.methods('EditMessageText')[0].text == 'Тарифов пока нет.'


async def test_plan_list_shows_plans(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Список тарифов содержит кнопки с названиями."""
    async with UnitOfWork() as uow:
        await uow.plans.add_plan('Месяц', 100, 30)

    await _press(admin_dispatcher, bot, 'admin_plan_list')

    edited = fake_session.methods('EditMessageText')[0]
    texts = [
        button.text for row in edited.reply_markup.inline_keyboard for button in row
    ]
    assert 'Месяц' in texts


async def test_plan_card(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Карточка тарифа показывает все поля."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)

    await _press(admin_dispatcher, bot, f'admin_plan_view:{plan.id}')

    text = fake_session.methods('EditMessageText')[0].text
    assert 'Название: Месяц' in text
    assert 'Стоимость: 100 звёзд' in text
    assert 'Период: 30 дн.' in text


async def test_plan_card_unknown_plan(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Несуществующий тариф даёт алерт."""
    await _press(admin_dispatcher, bot, 'admin_plan_view:999')

    answered = fake_session.methods('AnswerCallbackQuery')
    assert answered[0].text == 'Тариф не найден'
    assert answered[0].show_alert is True


async def test_plan_add_full_flow(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Добавление тарифа: название, стоимость, период."""
    await _press(admin_dispatcher, bot, 'admin_plan_add')
    await _send(admin_dispatcher, bot, 'Год')
    await _send(admin_dispatcher, bot, '900')
    await _send(admin_dispatcher, bot, '365')

    async with UnitOfWork() as uow:
        plans = await uow.plans.get_plans()

    assert len(plans) == 1
    assert (plans[0].title, plans[0].cost, plans[0].term) == ('Год', 900, 365)


async def test_plan_add_rejects_non_number(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Нечисловая стоимость не принимается."""
    await _press(admin_dispatcher, bot, 'admin_plan_add')
    await _send(admin_dispatcher, bot, 'Год')
    await _send(admin_dispatcher, bot, 'дорого')

    sent = fake_session.methods('SendMessage')
    assert sent[-1].text == 'Нужно целое число. Попробуйте ещё раз.'

    async with UnitOfWork() as uow:
        assert await uow.plans.get_plans() == []


async def test_plan_edit_cost(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Правка стоимости сохраняется."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)

    await _press(admin_dispatcher, bot, f'admin_plan_edit:{plan.id}:cost')
    await _send(admin_dispatcher, bot, '250')

    async with UnitOfWork() as uow:
        updated = await uow.plans.get_plan(plan.id)

    assert updated is not None
    assert updated.cost == 250


async def test_plan_edit_title(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Правка названия сохраняется."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)

    await _press(admin_dispatcher, bot, f'admin_plan_edit:{plan.id}:title')
    await _send(admin_dispatcher, bot, 'Год')

    async with UnitOfWork() as uow:
        updated = await uow.plans.get_plan(plan.id)

    assert updated is not None
    assert updated.title == 'Год'


async def test_plan_delete(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Удаление тарифа убирает его из базы."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)

    await _press(admin_dispatcher, bot, f'admin_plan_remove:{plan.id}')

    async with UnitOfWork() as uow:
        assert await uow.plans.get_plan(plan.id) is None


async def test_subscribers_empty(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Без подписчиков список сообщает об этом."""
    await _press(admin_dispatcher, bot, 'admin_subscribers')

    text = fake_session.methods('EditMessageText')[0].text
    assert text == 'Активных подписчиков нет.'


async def test_subscribers_list(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Список подписчиков содержит имя и остаток срока."""
    async with UnitOfWork() as uow:
        await uow.users.upsert_user(10, 'art', 'Art Dev')
        await uow.subscriptions.extend_subscription(10, 30)

    await _press(admin_dispatcher, bot, 'admin_subscribers')

    text = fake_session.methods('EditMessageText')[0].text
    assert 'Активные подписчики: 1' in text
    assert 'Art Dev (@art)' in text


async def test_payments_empty(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Без платежей админ получает алерт."""
    await _press(admin_dispatcher, bot, 'admin_payments')

    answered = fake_session.methods('AnswerCallbackQuery')
    assert answered[0].text == 'Платежей пока нет'


async def test_payments_sends_xlsx(
    admin_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """С платежами админ получает файл."""
    async with UnitOfWork() as uow:
        plan = await uow.plans.add_plan('Месяц', 100, 30)
        await uow.users.upsert_user(10, 'art', 'Art Dev')
        await uow.payments.start_payment(10, plan.id, 100)

    await _press(admin_dispatcher, bot, 'admin_payments')

    documents = fake_session.methods('SendDocument')
    assert len(documents) == 1
    assert documents[0].document.filename == 'payments.xlsx'
