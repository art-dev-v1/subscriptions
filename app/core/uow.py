from types import TracebackType

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session_factory
from app.repositories.payments import PaymentRepository
from app.repositories.plans import PlanRepository
from app.repositories.subscriptions import SubscriptionRepository
from app.repositories.users import UserRepository


class UnitOfWork:
    """Одна транзакция на обработку события: коммит при успехе, откат при ошибке."""

    def __init__(self) -> None:
        self._session: AsyncSession | None = None
        self.users: UserRepository
        self.plans: PlanRepository
        self.subscriptions: SubscriptionRepository
        self.payments: PaymentRepository

    async def __aenter__(self) -> 'UnitOfWork':
        self._session = get_session_factory()()
        self.users = UserRepository(self._session)
        self.plans = PlanRepository(self._session)
        self.subscriptions = SubscriptionRepository(self._session)
        self.payments = PaymentRepository(self._session)
        return self

    async def rollback(self) -> None:
        """Откатывает текущую транзакцию."""
        assert self._session is not None
        await self._session.rollback()

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        assert self._session is not None
        try:
            if exc_type is None:
                await self._session.commit()
            else:
                await self._session.rollback()
        finally:
            await self._session.close()
