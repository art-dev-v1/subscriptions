from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.tables.payments import Payment
from app.tables.plans import Plan
from app.tables.users import User

PENDING = 'pending'
PAID = 'paid'
FAILED = 'failed'
EXPIRED = 'expired'


@dataclass(frozen=True, slots=True)
class PaymentRow:
    """Строка выгрузки платежей для админа."""

    created_at: datetime
    username: str | None
    full_name: str
    plan_title: str
    amount: int
    status: str


class PaymentRepository:
    """Доступ к таблице платежей."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def start_payment(self, user_id: int, plan_id: int, amount: int) -> int:
        """Создаёт платёж в статусе pending и возвращает его id.

        id уходит в payload инвойса: до оплаты charge_id ещё неизвестен, и
        найти платёж после successful_payment можно только по нему.
        """
        payment = Payment(
            user_id=user_id,
            plan_id=plan_id,
            amount=amount,
            status=PENDING,
            charge_id=None,
        )
        self._session.add(payment)
        await self._session.flush()
        return payment.id

    async def mark_paid(self, payment_id: int, charge_id: str) -> bool:
        """Переводит pending-платёж в paid и записывает charge_id.

        Возвращает False, если платежа нет или он уже не pending: повторный
        successful_payment не должен продлевать подписку дважды.
        """
        payment = await self.get_payment(payment_id)
        if payment is None or payment.status != PENDING:
            return False
        payment.status = PAID
        payment.charge_id = charge_id
        await self._session.flush()
        return True

    async def set_status(self, payment_id: int, status: str) -> None:
        """Выставляет платежу произвольный статус."""
        payment = await self.get_payment(payment_id)
        if payment is None:
            return
        payment.status = status
        await self._session.flush()

    async def get_payment(self, payment_id: int) -> Payment | None:
        """Возвращает платёж по id или None."""
        result = await self._session.execute(
            select(Payment).where(Payment.id == payment_id)
        )
        return result.scalar_one_or_none()

    async def get_user_payments(self, user_id: int) -> list[Payment]:
        """Возвращает платежи пользователя от новых к старым."""
        result = await self._session.execute(
            select(Payment)
            .where(Payment.user_id == user_id)
            .order_by(Payment.id.desc())
        )
        return list(result.scalars().all())
    async def expire_stale_pending(self, older_than_hours: int) -> int:
        """Помечает брошенные pending-платежи как expired.

        Пользователь мог закрыть окно оплаты, и запись осталась висеть.
        Возвращает число помеченных платежей.
        """
        threshold = datetime.now(UTC) - timedelta(hours=older_than_hours)
        result = await self._session.execute(
            select(Payment).where(
                Payment.status == PENDING,
                Payment.created_at < threshold,
            )
        )
        payments = list(result.scalars().all())
        for payment in payments:
            payment.status = EXPIRED
        await self._session.flush()
        return len(payments)

    async def delete_expired(self, older_than_days: int) -> int:
        """Удаляет expired-платежи старше указанного числа дней."""
        threshold = datetime.now(UTC) - timedelta(days=older_than_days)
        result = await self._session.execute(
            delete(Payment).where(
                Payment.status == EXPIRED,
                Payment.created_at < threshold,
            )
        )
        return result.rowcount or 0

    async def get_payment_rows(self) -> list[PaymentRow]:
        """Возвращает все платежи с именами и названиями тарифов, новые первыми."""
        result = await self._session.execute(
            select(Payment, User, Plan)
            .join(User, User.user_id == Payment.user_id)
            .join(Plan, Plan.id == Payment.plan_id)
            .order_by(Payment.created_at.desc())
        )
        return [
            PaymentRow(
                created_at=payment.created_at,
                username=user.username,
                full_name=user.full_name,
                plan_title=plan.title,
                amount=payment.amount,
                status=payment.status,
            )
            for payment, user, plan in result.all()
        ]
