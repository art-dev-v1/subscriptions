from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.payments import EXPIRED, PAID, PENDING, PaymentRepository
from app.tables.payments import Payment
from app.tables.plans import Plan


async def _add_plan(session: AsyncSession) -> Plan:
    plan = Plan(title='Месяц', cost=50, term=30)
    session.add(plan)
    await session.flush()
    return plan


async def _add_payment(
    session: AsyncSession,
    plan_id: int,
    status: str,
    age_hours: int = 0,
) -> Payment:
    payment = Payment(
        user_id=1,
        plan_id=plan_id,
        amount=50,
        status=status,
        charge_id=None,
        created_at=datetime.now(UTC) - timedelta(hours=age_hours),
    )
    session.add(payment)
    await session.flush()
    return payment


@pytest.mark.asyncio
async def test_expire_stale_pending_marks_old_only(session: AsyncSession) -> None:
    """Старый pending становится expired, свежий и оплаченный не трогаются."""
    plan = await _add_plan(session)
    old = await _add_payment(session, plan.id, PENDING, age_hours=48)
    fresh = await _add_payment(session, plan.id, PENDING, age_hours=1)
    paid = await _add_payment(session, plan.id, PAID, age_hours=48)

    repo = PaymentRepository(session)
    count = await repo.expire_stale_pending(older_than_hours=24)

    assert count == 1
    assert old.status == EXPIRED
    assert fresh.status == PENDING
    assert paid.status == PAID


@pytest.mark.asyncio
async def test_expire_stale_pending_nothing_to_do(session: AsyncSession) -> None:
    """Если старых pending нет, возвращается ноль."""
    plan = await _add_plan(session)
    await _add_payment(session, plan.id, PENDING, age_hours=1)

    repo = PaymentRepository(session)
    assert await repo.expire_stale_pending(older_than_hours=24) == 0


@pytest.mark.asyncio
async def test_delete_expired_removes_old_only(session: AsyncSession) -> None:
    """Удаляются только expired старше срока хранения."""
    plan = await _add_plan(session)
    old_expired = await _add_payment(
        session, plan.id, EXPIRED, age_hours=24 * 40
    )
    fresh_expired = await _add_payment(
        session, plan.id, EXPIRED, age_hours=24 * 2
    )
    paid = await _add_payment(session, plan.id, PAID, age_hours=24 * 40)

    repo = PaymentRepository(session)
    deleted = await repo.delete_expired(older_than_days=30)

    assert deleted == 1
    remaining = {p.id for p in (await session.scalars(select(Payment))).all()}
    assert old_expired.id not in remaining
    assert fresh_expired.id in remaining
    assert paid.id in remaining
