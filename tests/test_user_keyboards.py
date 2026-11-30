from aiogram.types import InlineKeyboardMarkup

from app.keyboards.user import (
    user_back_keyboard,
    user_menu_keyboard,
    user_plans_keyboard,
)
from app.tables.plans import Plan


def _buttons(markup: InlineKeyboardMarkup) -> list[tuple[str, str]]:
    """Пары «текст кнопки — callback_data» в порядке вывода."""
    return [
        (button.text, button.callback_data)
        for row in markup.inline_keyboard
        for button in row
    ]


def _plan(plan_id: int, title: str, cost: int, term: int = 30) -> Plan:
    """Тариф для клавиатуры."""
    return Plan(id=plan_id, title=title, cost=cost, term=term)


def test_menu_without_subscription_offers_buy() -> None:
    """Без подписки кнопка называется «Купить подписку»."""
    buttons = _buttons(user_menu_keyboard(False))

    assert buttons[0] == ('Статус', 'user_status')
    assert buttons[1] == ('Купить подписку', 'user_buy')


def test_menu_with_subscription_offers_renew() -> None:
    """С подпиской кнопка называется «Продлить подписку»."""
    buttons = _buttons(user_menu_keyboard(True))

    assert buttons[1] == ('Продлить подписку', 'user_buy')


def test_menu_buttons_in_column() -> None:
    """Кнопки меню идут по одной в ряд."""
    markup = user_menu_keyboard(False)

    assert len(markup.inline_keyboard) == 2


def test_plans_keyboard_lists_plans() -> None:
    """Каждый тариф — отдельная кнопка с ценой."""
    markup = user_plans_keyboard([_plan(1, 'Месяц', 100), _plan(2, 'Год', 900)])
    buttons = _buttons(markup)

    assert buttons[0] == ('Месяц — 100 звёзд', 'user_plan:1')
    assert buttons[1] == ('Год — 900 звёзд', 'user_plan:2')


def test_plans_keyboard_has_back() -> None:
    """В конце списка тарифов есть возврат в меню."""
    buttons = _buttons(user_plans_keyboard([_plan(1, 'Месяц', 100)]))

    assert buttons[-1] == ('Назад', 'user_menu')


def test_plans_keyboard_empty_has_only_back() -> None:
    """Без тарифов остаётся только кнопка возврата."""
    buttons = _buttons(user_plans_keyboard([]))

    assert buttons == [('Назад', 'user_menu')]


def test_back_keyboard_single_button() -> None:
    """Клавиатура возврата содержит одну кнопку."""
    buttons = _buttons(user_back_keyboard())

    assert buttons == [('Назад', 'user_menu')]
