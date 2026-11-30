from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from aiogram import Bot, Dispatcher
from aiogram.types import CallbackQuery, Update

from app.core.uow import UnitOfWork
from app.handlers.user import start as start_handler
from app.handlers.user import status as status_handler
from app.middlewares.uow import UnitOfWorkMiddleware
from tests.fakes import FakeSession, make_message, make_update_message, make_user


@pytest.fixture
def user_dispatcher() -> Iterator[Dispatcher]:
    """Диспетчер с пользовательскими роутерами и настоящим UnitOfWork.

    Роутеры — модульные синглтоны, повторно подключить их нельзя, поэтому
    после теста родитель снимается.
    """
    dispatcher = Dispatcher()
    for observer in (dispatcher.message, dispatcher.callback_query):
        observer.middleware(UnitOfWorkMiddleware())

    routers = (start_handler.router, status_handler.router)
    for router in routers:
        dispatcher.include_router(router)
    yield dispatcher
    # Публичного способа отвязать роутер нет, а модульные роутеры живут между
    # тестами: без сброса второй include_router упадёт с RuntimeError.
    for router in routers:
        router._parent_router = None
    dispatcher.sub_routers.clear()


def _callback(data: str, user_id: int = 10) -> CallbackQuery:
    """Нажатие кнопки в меню."""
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


async def test_start_sends_greeting(
    user_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """На /start бот отвечает текстом из настроек."""
    await user_dispatcher.feed_update(
        bot, make_update_message(make_message('/start'))
    )

    sent = fake_session.methods('SendMessage')
    assert len(sent) == 1
    assert sent[0].text == 'Добро пожаловать!'


async def test_start_without_subscription_offers_buy(
    user_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Без подписки в меню кнопка «Купить подписку»."""
    await user_dispatcher.feed_update(
        bot, make_update_message(make_message('/start'))
    )

    markup = fake_session.methods('SendMessage')[0].reply_markup
    texts = [button.text for row in markup.inline_keyboard for button in row]
    assert 'Купить подписку' in texts


async def test_start_with_subscription_offers_renew(
    user_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """С подпиской в меню кнопка «Продлить подписку»."""
    async with UnitOfWork() as uow:
        await uow.subscriptions.extend_subscription(10, 30)

    await user_dispatcher.feed_update(
        bot, make_update_message(make_message('/start'))
    )

    markup = fake_session.methods('SendMessage')[0].reply_markup
    texts = [button.text for row in markup.inline_keyboard for button in row]
    assert 'Продлить подписку' in texts


async def test_status_without_subscription(
    user_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Без подписки статус сообщает, что её нет."""
    await _press(user_dispatcher, bot, 'user_status')

    edited = fake_session.methods('EditMessageText')
    assert len(edited) == 1
    assert edited[0].text == 'Подписки нет.'


async def test_status_active_subscription(
    user_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Активная подписка показывает остаток срока."""
    async with UnitOfWork() as uow:
        await uow.subscriptions.extend_subscription(10, 30)

    await _press(user_dispatcher, bot, 'user_status')

    text = fake_session.methods('EditMessageText')[0].text
    assert text.startswith('Подписка активна. Осталось:')
    assert 'дн.' in text


async def test_status_expired_subscription(
    user_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Истёкшая подписка так и называется."""
    async with UnitOfWork() as uow:
        subscription = await uow.subscriptions.extend_subscription(10, 1)
        subscription.expires_at = datetime.now(UTC) - timedelta(days=1)

    await _press(user_dispatcher, bot, 'user_status')

    assert fake_session.methods('EditMessageText')[0].text == 'Подписка истекла.'


async def test_user_menu_returns_to_menu(
    user_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """Кнопка «Назад» возвращает в меню."""
    await _press(user_dispatcher, bot, 'user_menu')

    edited = fake_session.methods('EditMessageText')
    assert edited[0].text == 'Меню:'
    assert edited[0].reply_markup is not None


async def test_status_answers_callback(
    user_dispatcher: Dispatcher,
    bot: Bot,
    fake_session: FakeSession,
    app_database: None,
) -> None:
    """После статуса callback закрывается ответом."""
    await _press(user_dispatcher, bot, 'user_status')

    assert len(fake_session.methods('AnswerCallbackQuery')) == 1
