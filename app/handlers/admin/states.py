from aiogram.fsm.state import State, StatesGroup


class AdminPlanStates(StatesGroup):
    """Состояния добавления и правки тарифа."""

    waiting_title = State()
    waiting_cost = State()
    waiting_term = State()
    waiting_edit_value = State()
