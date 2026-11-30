from app.keyboards.callbacks import (
    AdminMenuCallback,
    AdminPaymentsCallback,
    AdminPlanAddCallback,
    AdminPlanDeleteCallback,
    AdminPlanEditCallback,
    AdminPlanListCallback,
    AdminPlanRemoveCallback,
    AdminPlanViewCallback,
    AdminPlansCallback,
    AdminSubscribersCallback,
    UserBuyCallback,
    UserMenuCallback,
    UserPlanCallback,
    UserStatusCallback,
)


def test_user_plan_roundtrip() -> None:
    """CallbackData тарифа восстанавливается из строки."""
    packed = UserPlanCallback(id=7).pack()

    assert UserPlanCallback.unpack(packed).id == 7


def test_admin_plan_edit_roundtrip() -> None:
    """Правка поля тарифа восстанавливается вместе с полем."""
    packed = AdminPlanEditCallback(id=3, field='cost').pack()
    unpacked = AdminPlanEditCallback.unpack(packed)

    assert unpacked.id == 3
    assert unpacked.field == 'cost'


def test_admin_plan_view_roundtrip() -> None:
    """Карточка тарифа восстанавливается по id."""
    packed = AdminPlanViewCallback(id=5).pack()

    assert AdminPlanViewCallback.unpack(packed).id == 5


def test_admin_plan_remove_roundtrip() -> None:
    """Удаление тарифа восстанавливается по id."""
    packed = AdminPlanRemoveCallback(id=9).pack()

    assert AdminPlanRemoveCallback.unpack(packed).id == 9


def test_prefixes_are_unique() -> None:
    """Префиксы всех колбэков различаются."""
    callbacks = [
        AdminMenuCallback,
        AdminPlansCallback,
        AdminSubscribersCallback,
        AdminPaymentsCallback,
        AdminPlanListCallback,
        AdminPlanAddCallback,
        AdminPlanDeleteCallback,
        AdminPlanRemoveCallback,
        AdminPlanViewCallback,
        AdminPlanEditCallback,
        UserStatusCallback,
        UserBuyCallback,
        UserPlanCallback,
        UserMenuCallback,
    ]

    prefixes = [callback.__prefix__ for callback in callbacks]

    assert len(prefixes) == len(set(prefixes))


def test_empty_callbacks_pack_to_prefix() -> None:
    """Колбэки без полей пакуются в один префикс."""
    assert UserMenuCallback().pack() == 'user_menu'
    assert AdminMenuCallback().pack() == 'admin_menu'
