from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.tables.plans import Plan


class PlanRepository:
    """Доступ к таблице тарифов."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_plan(self, title: str, cost: int, term: int) -> Plan:
        """Создаёт тариф и возвращает его."""
        plan = Plan(title=title, cost=cost, term=term)
        self._session.add(plan)
        await self._session.flush()
        return plan

    async def delete_plan(self, plan_id: int) -> None:
        """Удаляет тариф по id."""
        await self._session.execute(delete(Plan).where(Plan.id == plan_id))

    async def update_plan(
        self,
        plan_id: int,
        title: str | None = None,
        cost: int | None = None,
        term: int | None = None,
    ) -> None:
        """Меняет переданные поля тарифа, остальные оставляет как есть."""
        values: dict[str, object] = {}
        if title is not None:
            values['title'] = title
        if cost is not None:
            values['cost'] = cost
        if term is not None:
            values['term'] = term
        if not values:
            return
        await self._session.execute(
            update(Plan).where(Plan.id == plan_id).values(**values)
        )

    async def get_plan(self, plan_id: int) -> Plan | None:
        """Возвращает тариф по id или None."""
        result = await self._session.execute(select(Plan).where(Plan.id == plan_id))
        return result.scalar_one_or_none()

    async def get_plans(self) -> list[Plan]:
        """Возвращает все тарифы по возрастанию id."""
        result = await self._session.execute(select(Plan).order_by(Plan.id))
        return list(result.scalars().all())
