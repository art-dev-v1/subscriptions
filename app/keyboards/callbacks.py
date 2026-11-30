from aiogram.filters.callback_data import CallbackData


class AdminMenuCallback(CallbackData, prefix='admin_menu'):
    """Возврат в главное меню админа."""


class AdminPlansCallback(CallbackData, prefix='admin_plans'):
    """Меню раздела «Тарифы»."""

class AdminSubscribersCallback(CallbackData, prefix='admin_subscribers'):
    """Список активных подписчиков."""

class AdminPaymentsCallback(CallbackData, prefix='admin_payments'):
    """Выгрузка платежей в xlsx."""

class UserStatusCallback(CallbackData, prefix='user_status'):
    """Показ статуса подписки."""


class UserBuyCallback(CallbackData, prefix='user_buy'):
    """Список тарифов для покупки или продления."""


class UserPlanCallback(CallbackData, prefix='user_plan'):
    """Выбор тарифа и выставление счёта."""

    id: int


class UserMenuCallback(CallbackData, prefix='user_menu'):
    """Возврат в главное меню пользователя."""


class AdminPlanListCallback(CallbackData, prefix='admin_plan_list'):
    """Список тарифов."""


class AdminPlanAddCallback(CallbackData, prefix='admin_plan_add'):
    """Добавление тарифа."""


class AdminPlanDeleteCallback(CallbackData, prefix='admin_plan_delete'):
    """Список тарифов для удаления."""


class AdminPlanRemoveCallback(CallbackData, prefix='admin_plan_remove'):
    """Удаление конкретного тарифа."""

    id: int


class AdminPlanViewCallback(CallbackData, prefix='admin_plan_view'):
    """Карточка тарифа."""

    id: int


class AdminPlanEditCallback(CallbackData, prefix='admin_plan_edit'):
    """Правка поля тарифа."""

    id: int
    field: str
