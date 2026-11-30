from aiogram.types import InlineKeyboardMarkup

from app.keyboards.admin import (
    admin_menu_keyboard,
    admin_plan_added_keyboard,
    admin_plan_card_keyboard,
    admin_plan_delete_keyboard,
    admin_plan_list_keyboard,
    admin_plans_keyboard,
    with_back,
)
from app.keyboards.callbacks import AdminMenuCallback
from app.tables.plans import Plan


def _buttons(markup: InlineKeyboardMarkup) -> list[tuple[str, str]]:
    """Пары «текст кнопки — callback_data» в порядке вывода."""
    return [
        (button.text, button.callback_data)
        for row in markup.inline_keyboard
        for button in row
    ]


def _plan(plan_id: int, title: str) -> Plan:
    """Тариф для клавиатуры."""
    return Plan(id=plan_id, title=title, cost=100, term=30)


def test_admin_menu_sections() -> None:
    """Главное меню админа содержит три раздела."""
    buttons = _buttons(admin_menu_keyboard())

    assert buttons == [
        ('Тарифы', 'admin_plans'),
        ('Подписчики', 'admin_subscribers'),
        ('Платежи', 'admin_payments'),
    ]


def test_plans_menu_actions() -> None:
    """Меню тарифов: список, добавление, удаление и возврат."""
    buttons = _buttons(admin_plans_keyboard())

    assert buttons == [
        ('Список тарифов', 'admin_plan_list'),
        ('Добавить тариф', 'admin_plan_add'),
        ('Удалить тариф', 'admin_plan_delete'),
        ('Назад', 'admin_menu'),
    ]


def test_plan_list_opens_card() -> None:
    """Кнопка тарифа открывает его карточку."""
    buttons = _buttons(admin_plan_list_keyboard([_plan(4, 'Месяц')]))

    assert buttons[0] == ('Месяц', 'admin_plan_view:4')
    assert buttons[-1] == ('Назад', 'admin_plans')


def test_plan_card_has_three_fields() -> None:
    """Карточка даёт править три поля и вернуться к списку."""
    buttons = _buttons(admin_plan_card_keyboard(4))

    assert buttons == [
        ('Название', 'admin_plan_edit:4:title'),
        ('Стоимость', 'admin_plan_edit:4:cost'),
        ('Период', 'admin_plan_edit:4:term'),
        ('Назад', 'admin_plan_list'),
    ]


def test_delete_keyboard_lists_plans() -> None:
    """Список удаления ведёт на удаление конкретного тарифа."""
    buttons = _buttons(admin_plan_delete_keyboard([_plan(4, 'Месяц')]))

    assert buttons[0] == ('Месяц', 'admin_plan_remove:4')
    assert buttons[-1] == ('Назад', 'admin_plans')


def test_added_keyboard_offers_more() -> None:
    """После добавления можно добавить ещё или вернуться к списку."""
    buttons = _buttons(admin_plan_added_keyboard())

    assert buttons == [
        ('Добавить ещё', 'admin_plan_add'),
        ('Назад', 'admin_plan_list'),
    ]


def test_with_back_appends_button() -> None:
    """with_back добавляет кнопку возврата в конец."""
    from aiogram.utils.keyboard import InlineKeyboardBuilder

    builder = InlineKeyboardBuilder()
    builder.button(text='Действие', callback_data='action')

    buttons = _buttons(with_back(builder, AdminMenuCallback()))

    assert buttons == [('Действие', 'action'), ('Назад', 'admin_menu')]
