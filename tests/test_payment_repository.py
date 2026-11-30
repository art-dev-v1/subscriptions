from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.payments import FAILED, PAID, PENDING, PaymentRepository
from app.repositories.plans import PlanRepository
from app.repositories.users import UserRepository


async def _prepare(session: AsyncSession) -> tuple[PaymentRepository, int]:
    """Готовит тариф и возвращает репозиторий платежей с id тарифа."""
    plan = await PlanRepository(session).add_plan('Месяц', 100, 30)
    return PaymentRepository(session), plan.id


async def test_start_payment_creates_pending(session: AsyncSession) -> None:
    """Новый платёж создаётся в статусе pending без charge_id."""
    repository, plan_id = await _prepare(session)

    payment_id = await repository.start_payment(10, plan_id, 100)
    payment = await repository.get_payment(payment_id)

    assert payment is not None
    assert payment.status == PENDING
    assert payment.charge_id is None
    assert payment.amount == 100
    assert payment.user_id == 10


async def test_mark_paid_moves_pending_to_paid(session: AsyncSession) -> None:
    """pending переходит в paid и получает charge_id."""
    repository, plan_id = await _prepare(session)
    payment_id = await repository.start_payment(10, plan_id, 100)

    result = await repository.mark_paid(payment_id, 'charge-1')
    payment = await repository.get_payment(payment_id)

    assert result is True
    assert payment is not None
    assert payment.status == PAID
    assert payment.charge_id == 'charge-1'


async def test_mark_paid_is_idempotent(session: AsyncSession) -> None:
    """Повторный successful_payment не продлевает подписку дважды."""
    repository, plan_id = await _prepare(session)
    payment_id = await repository.start_payment(10, plan_id, 100)
    await repository.mark_paid(payment_id, 'charge-1')

    second = await repository.mark_paid(payment_id, 'charge-2')
    payment = await repository.get_payment(payment_id)

    assert second is False
    assert payment is not None
    assert payment.charge_id == 'charge-1'


async def test_mark_paid_unknown_payment_returns_false(session: AsyncSession) -> None:
    """Несуществующий платёж не оплачивается."""
    repository, _ = await _prepare(session)

    assert await repository.mark_paid(999, 'charge-1') is False


async def test_mark_paid_failed_payment_returns_false(session: AsyncSession) -> None:
    """Платёж в статусе failed повторно не оплачивается."""
    repository, plan_id = await _prepare(session)
    payment_id = await repository.start_payment(10, plan_id, 100)
    await repository.set_status(payment_id, FAILED)

    assert await repository.mark_paid(payment_id, 'charge-1') is False


async def test_set_status_changes_status(session: AsyncSession) -> None:
    """Статус выставляется произвольно."""
    repository, plan_id = await _prepare(session)
    payment_id = await repository.start_payment(10, plan_id, 100)

    await repository.set_status(payment_id, FAILED)
    payment = await repository.get_payment(payment_id)

    assert payment is not None
    assert payment.status == FAILED


async def test_set_status_unknown_payment_does_nothing(session: AsyncSession) -> None:
    """Статус несуществующего платежа не падает."""
    repository, _ = await _prepare(session)

    await repository.set_status(999, FAILED)

    assert await repository.get_payment(999) is None


async def test_get_user_payments_orders_newest_first(session: AsyncSession) -> None:
    """Платежи пользователя идут от новых к старым."""
    repository, plan_id = await _prepare(session)
    first = await repository.start_payment(10, plan_id, 100)
    second = await repository.start_payment(10, plan_id, 100)
    await repository.start_payment(11, plan_id, 100)

    payments = await repository.get_user_payments(10)

    assert [payment.id for payment in payments] == [second, first]


async def test_get_user_payments_empty(session: AsyncSession) -> None:
    """Без платежей возвращается пустой список."""
    repository, _ = await _prepare(session)

    assert await repository.get_user_payments(10) == []


async def test_get_payment_rows_joins_names_and_plan(session: AsyncSession) -> None:
    """Выгрузка содержит имя пользователя и название тарифа."""
    repository, plan_id = await _prepare(session)
    await UserRepository(session).upsert_user(10, 'art', 'Art Dev')
    await repository.start_payment(10, plan_id, 100)

    rows = await repository.get_payment_rows()

    assert len(rows) == 1
    assert rows[0].username == 'art'
    assert rows[0].full_name == 'Art Dev'
    assert rows[0].plan_title == 'Месяц'
    assert rows[0].amount == 100
    assert rows[0].status == PENDING


async def test_get_payment_rows_orders_newest_first(session: AsyncSession) -> None:
    """Выгрузка идёт от новых платежей к старым."""
    repository, plan_id = await _prepare(session)
    await UserRepository(session).upsert_user(10, 'art', 'Art Dev')
    await repository.start_payment(10, plan_id, 100)
    await repository.start_payment(10, plan_id, 100)

    rows = await repository.get_payment_rows()

    assert len(rows) == 2
    assert rows[0].created_at >= rows[1].created_at


async def test_get_payment_rows_empty(session: AsyncSession) -> None:
    """Без платежей выгрузка пустая."""
    repository, _ = await _prepare(session)

    assert await repository.get_payment_rows() == []
