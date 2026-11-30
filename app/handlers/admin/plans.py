from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.core.uow import UnitOfWork
from app.filters.is_admin import IsAdminFilter
from app.handlers.admin.states import AdminPlanStates
from app.keyboards.admin import (
    admin_plan_added_keyboard,
    admin_plan_card_keyboard,
    admin_plan_delete_keyboard,
    admin_plan_list_keyboard,
    with_back,
)
from app.keyboards.callbacks import (
    AdminPlanAddCallback,
    AdminPlanDeleteCallback,
    AdminPlanEditCallback,
    AdminPlanListCallback,
    AdminPlanRemoveCallback,
    AdminPlanViewCallback,
    AdminPlansCallback,
)
from app.tables.plans import Plan

router = Router(name='admin_plans')
router.message.filter(IsAdminFilter())
router.callback_query.filter(IsAdminFilter())

FIELD_TITLES = {
    'title': 'название',
    'cost': 'стоимость',
    'term': 'период',
}


def plan_card_text(plan: Plan) -> str:
    """Текст карточки тарифа."""
    return (
        f'Тариф #{plan.id}\n'
        f'Название: {plan.title}\n'
        f'Стоимость: {plan.cost} звёзд\n'
        f'Период: {plan.term} дн.'
    )


@router.callback_query(AdminPlanListCallback.filter(), StateFilter(None))
async def on_plan_list(callback: CallbackQuery, uow: UnitOfWork) -> None:
    """Показывает список тарифов."""
    plans = await uow.plans.get_plans()
    if not plans:
        await callback.message.edit_text(
            'Тарифов пока нет.',
            reply_markup=admin_plan_list_keyboard(plans),
        )
        await callback.answer()
        return
    await callback.message.edit_text(
        'Выберите тариф:',
        reply_markup=admin_plan_list_keyboard(plans),
    )
    await callback.answer()


@router.callback_query(AdminPlanViewCallback.filter(), StateFilter(None))
async def on_plan_view(
    callback: CallbackQuery, callback_data: AdminPlanViewCallback, uow: UnitOfWork
) -> None:
    """Показывает карточку тарифа с кнопками правки полей."""
    plan = await uow.plans.get_plan(callback_data.id)
    if plan is None:
        await callback.answer('Тариф не найден', show_alert=True)
        return
    await callback.message.edit_text(
        plan_card_text(plan),
        reply_markup=admin_plan_card_keyboard(plan.id),
    )
    await callback.answer()


@router.callback_query(AdminPlanEditCallback.filter(), StateFilter(None))
async def on_plan_edit(
    callback: CallbackQuery,
    callback_data: AdminPlanEditCallback,
    state: FSMContext,
    uow: UnitOfWork,
) -> None:
    """Просит ввести новое значение выбранного поля."""
    plan = await uow.plans.get_plan(callback_data.id)
    if plan is None:
        await callback.answer('Тариф не найден', show_alert=True)
        return

    await state.set_state(AdminPlanStates.waiting_edit_value)
    await state.update_data(plan_id=plan.id, field=callback_data.field)

    builder = admin_plan_card_keyboard(plan.id)
    await callback.message.edit_text(
        f'Введите новое значение: {FIELD_TITLES[callback_data.field]}.',
        reply_markup=builder,
    )
    await callback.answer()


@router.message(AdminPlanStates.waiting_edit_value, F.text)
async def on_plan_edit_value(
    message: Message, state: FSMContext, uow: UnitOfWork
) -> None:
    """Сохраняет новое значение поля и возвращает карточку тарифа."""
    data = await state.get_data()
    plan_id: int = data['plan_id']
    field: str = data['field']
    value = message.text.strip()

    if field == 'title':
        await uow.plans.update_plan(plan_id, title=value)
    else:
        if not value.isdigit():
            await message.answer('Нужно целое число. Попробуйте ещё раз.')
            return
        number = int(value)
        if field == 'cost':
            await uow.plans.update_plan(plan_id, cost=number)
        else:
            await uow.plans.update_plan(plan_id, term=number)

    await state.clear()
    plan = await uow.plans.get_plan(plan_id)
    if plan is None:
        await message.answer('Тариф не найден.')
        return
    await message.answer(
        plan_card_text(plan),
        reply_markup=admin_plan_card_keyboard(plan.id),
    )


@router.callback_query(AdminPlanAddCallback.filter(), StateFilter(None))
async def on_plan_add(callback: CallbackQuery, state: FSMContext) -> None:
    """Просит ввести название нового тарифа."""
    await state.set_state(AdminPlanStates.waiting_title)
    await callback.message.edit_text(
        'Введите название тарифа:',
        reply_markup=with_back(InlineKeyboardBuilder(), AdminPlansCallback()),
    )
    await callback.answer()


@router.message(AdminPlanStates.waiting_title, F.text)
async def on_plan_title(message: Message, state: FSMContext) -> None:
    """Запоминает название и просит ввести стоимость."""
    await state.update_data(title=message.text.strip())
    await state.set_state(AdminPlanStates.waiting_cost)
    await message.answer('Введите стоимость в звёздах:')


@router.message(AdminPlanStates.waiting_cost, F.text)
async def on_plan_cost(message: Message, state: FSMContext) -> None:
    """Запоминает стоимость и просит ввести период."""
    value = message.text.strip()
    if not value.isdigit():
        await message.answer('Нужно целое число. Попробуйте ещё раз.')
        return
    await state.update_data(cost=int(value))
    await state.set_state(AdminPlanStates.waiting_term)
    await message.answer('Введите период в днях:')


@router.message(AdminPlanStates.waiting_term, F.text)
async def on_plan_term(
    message: Message, state: FSMContext, uow: UnitOfWork
) -> None:
    """Сохраняет тариф и показывает список тарифов."""
    value = message.text.strip()
    if not value.isdigit():
        await message.answer('Нужно целое число. Попробуйте ещё раз.')
        return

    data = await state.get_data()
    await uow.plans.add_plan(
        title=data['title'], cost=data['cost'], term=int(value)
    )
    await state.clear()

    plans = await uow.plans.get_plans()
    await message.answer(
        'Тариф добавлен.',
        reply_markup=admin_plan_added_keyboard(),
    )
    await message.answer(
        'Выберите тариф:',
        reply_markup=admin_plan_list_keyboard(plans),
    )


@router.callback_query(AdminPlanDeleteCallback.filter(), StateFilter(None))
async def on_plan_delete_menu(callback: CallbackQuery, uow: UnitOfWork) -> None:
    """Показывает список тарифов для удаления."""
    plans = await uow.plans.get_plans()
    await callback.message.edit_text(
        'Выберите тариф для удаления:',
        reply_markup=admin_plan_delete_keyboard(plans),
    )
    await callback.answer()


@router.callback_query(AdminPlanRemoveCallback.filter(), StateFilter(None))
async def on_plan_remove(
    callback: CallbackQuery, callback_data: AdminPlanRemoveCallback, uow: UnitOfWork
) -> None:
    """Удаляет тариф и показывает обновлённый список для удаления."""
    await uow.plans.delete_plan(callback_data.id)
    plans = await uow.plans.get_plans()
    if not plans:
        await callback.message.edit_text(
            'Тариф удалён. Тарифов больше нет.',
            reply_markup=admin_plan_delete_keyboard(plans),
        )
        await callback.answer()
        return
    await callback.message.edit_text(
        'Тариф удалён. Выберите следующий для удаления:',
        reply_markup=admin_plan_delete_keyboard(plans),
    )
    await callback.answer()


@router.message(
    StateFilter(
        AdminPlanStates.waiting_title,
        AdminPlanStates.waiting_cost,
        AdminPlanStates.waiting_term,
        AdminPlanStates.waiting_edit_value,
    )
)
async def on_plan_wrong(message: Message) -> None:
    """Подсказывает, что нужен текст."""
    await message.answer('Пожалуйста, отправьте текст.')
