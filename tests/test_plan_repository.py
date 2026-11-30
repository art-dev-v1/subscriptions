from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.plans import PlanRepository


async def test_add_plan_returns_plan_with_id(session: AsyncSession) -> None:
    """Созданный тариф получает id и переданные поля."""
    repository = PlanRepository(session)

    plan = await repository.add_plan('Месяц', 100, 30)

    assert plan.id is not None
    assert plan.title == 'Месяц'
    assert plan.cost == 100
    assert plan.term == 30


async def test_get_plans_orders_by_id(session: AsyncSession) -> None:
    """Список тарифов идёт по возрастанию id."""
    repository = PlanRepository(session)
    await repository.add_plan('Первый', 10, 1)
    await repository.add_plan('Второй', 20, 2)

    plans = await repository.get_plans()

    assert [plan.title for plan in plans] == ['Первый', 'Второй']


async def test_get_plans_empty(session: AsyncSession) -> None:
    """Без тарифов возвращается пустой список."""
    repository = PlanRepository(session)

    assert await repository.get_plans() == []


async def test_get_plan_returns_none_for_unknown_id(session: AsyncSession) -> None:
    """Неизвестный id даёт None."""
    repository = PlanRepository(session)

    assert await repository.get_plan(123) is None


async def test_update_plan_changes_only_given_fields(session: AsyncSession) -> None:
    """Правка одного поля не трогает остальные."""
    repository = PlanRepository(session)
    plan = await repository.add_plan('Месяц', 100, 30)

    await repository.update_plan(plan.id, cost=150)
    updated = await repository.get_plan(plan.id)

    assert updated is not None
    assert updated.cost == 150
    assert updated.title == 'Месяц'
    assert updated.term == 30


async def test_update_plan_changes_all_fields(session: AsyncSession) -> None:
    """Можно поменять все три поля сразу."""
    repository = PlanRepository(session)
    plan = await repository.add_plan('Месяц', 100, 30)

    await repository.update_plan(plan.id, title='Год', cost=900, term=365)
    updated = await repository.get_plan(plan.id)

    assert updated is not None
    assert (updated.title, updated.cost, updated.term) == ('Год', 900, 365)


async def test_update_plan_without_values_does_nothing(session: AsyncSession) -> None:
    """Пустой набор полей не ломает тариф."""
    repository = PlanRepository(session)
    plan = await repository.add_plan('Месяц', 100, 30)

    await repository.update_plan(plan.id)
    updated = await repository.get_plan(plan.id)

    assert updated is not None
    assert (updated.title, updated.cost, updated.term) == ('Месяц', 100, 30)


async def test_update_unknown_plan_does_nothing(session: AsyncSession) -> None:
    """Правка несуществующего тарифа не падает."""
    repository = PlanRepository(session)

    await repository.update_plan(999, cost=1)

    assert await repository.get_plan(999) is None


async def test_delete_plan_removes_row(session: AsyncSession) -> None:
    """Удалённый тариф больше не находится."""
    repository = PlanRepository(session)
    plan = await repository.add_plan('Месяц', 100, 30)

    await repository.delete_plan(plan.id)

    assert await repository.get_plan(plan.id) is None


async def test_delete_unknown_plan_does_nothing(session: AsyncSession) -> None:
    """Удаление несуществующего тарифа не падает."""
    repository = PlanRepository(session)

    await repository.delete_plan(999)

    assert await repository.get_plans() == []
